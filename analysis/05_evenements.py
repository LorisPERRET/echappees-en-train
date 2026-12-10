"""D. Reconnaître le genre d'un événement, pour en proposer selon le profil du voyageur.

Apprentissage supervisé de texte. Les étiquettes d'entraînement viennent des types DATAtourisme précis et
des règles de mots-clés (étiquettes « faibles », gratuites mais imparfaites). La mesure, elle, se fait sur
120 événements annotés un à un, tirés APRÈS l'écriture des règles et jamais montrés au modèle.

Usage : python analysis/05_evenements.py
Sorties : docs/figures/evenements-*.png, docs/resultats/evenements.json, data/processed/evenements.csv
"""

from __future__ import annotations

import json

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, KFold, cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline, make_union
from sklearn.svm import LinearSVC

from categories_evenements import CATEGORIES, generique, par_regle, par_type
from features import FIGURES, RESULTATS, ROOT  # ajoute aussi etl/ au chemin Python
from config import PROFILS_TYPES

GRAINE = 42
ENCRE, RAIL, GRIS = "#17324D", "#F2B705", "#5A6B7D"
plt.rcParams.update({"font.family": "sans-serif", "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "font.size": 9})


def vecteurs():
    """Mots et paires de mots, plus morceaux de mots (pour « atelier »/« ateliers », fautes de frappe)."""
    return make_union(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, strip_accents="unicode"),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True,
                        strip_accents="unicode", max_features=60_000))


MODELES = {
    "Naïf bayésien": MultinomialNB(alpha=0.1),
    "SVM linéaire": CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced", random_state=GRAINE), cv=3),
    "Régression logistique": LogisticRegression(C=10, class_weight="balanced", max_iter=2000),
}


def main() -> None:
    con = duckdb.connect(str(ROOT / "data" / "processed" / "escapades.duckdb"), read_only=True)
    e = con.execute("""SELECT id_lieu, nom, description, types, createur FROM lieux
                       WHERE theme = 'Événements' ORDER BY id_lieu""").df()
    e["description"] = e.description.map(lambda d: d if isinstance(d, str) else "")
    e["types"] = e.types.map(list)
    e["texte"] = e.nom + " . " + e.nom + " . " + e.description.str.slice(0, 400)
    e["generique"] = e.types.map(generique)
    e["cat_type"] = e.types.map(par_type)
    e["cat_regle"] = [par_regle(n, d) for n, d in zip(e.nom, e.description)]

    # Le fichier d'annotations contient le texte : la mesure reste possible quand ces événements sont passés.
    ann = pd.read_csv(ROOT / "data" / "annotations" / "evenements.csv", dtype=str).fillna("")
    ann["texte"] = ann.nom + " . " + ann.nom + " . " + ann.description.str.slice(0, 400)
    ann["cat_regle"] = [par_regle(n, d) for n, d in zip(ann.nom, ann.description)]
    reglage, test = ann[ann.lot == "reglage"], ann[ann.lot == "test"]

    # Entraînement : tout sauf les événements annotés ET leurs homonymes (« Loto » publié 12 fois).
    vus = set(ann.nom)
    libre = e[~e.nom.isin(vus)]
    types_seuls = libre[libre.cat_type.notna() & ~libre.generique].assign(y=lambda d: d.cat_type)
    regles = libre[libre.generique & libre.cat_regle.notna()].assign(y=lambda d: d.cat_regle)
    faible = pd.concat([types_seuls, regles])
    complet = pd.concat([faible, reglage.assign(y=reglage.categorie)])
    poids = np.r_[np.ones(len(faible)), np.full(len(reglage), 3.0)]   # annotation humaine = 3 étiquettes faibles

    def mesure(pred) -> dict:
        y, rng = test.categorie.to_numpy(), np.random.default_rng(GRAINE)
        pred = np.asarray(pred, dtype=object)
        tirages = [accuracy_score(y[i], pred[i]) for i in (rng.integers(0, len(y), len(y)) for _ in range(2000))]
        return {"exactitude": accuracy_score(y, pred),
                "f1_macro": f1_score(y, pred, average="macro", zero_division=0, labels=sorted(set(y))),
                "ic95": [float(np.percentile(tirages, q)) for q in (2.5, 97.5)]}

    majoritaire = reglage.categorie.mode()[0]
    res = {"Classe majoritaire": mesure([majoritaire] * len(test)),
           "Règles de mots-clés": mesure(test.cat_regle.fillna(majoritaire))}
    base = make_pipeline(vecteurs(), MODELES["Régression logistique"])
    preds = {}
    m = clone(base).fit(types_seuls.texte, types_seuls.y)
    res["Appris sur les types publiés"] = mesure(m.predict(test.texte))
    m = clone(base).fit(faible.texte, faible.y)
    res["Appris sur types + règles"] = mesure(m.predict(test.texte))
    for nom, est in MODELES.items():
        m = make_pipeline(vecteurs(), clone(est))
        m.fit(complet.texte, complet.y, **{f"{m.steps[-1][0]}__sample_weight": poids})
        preds[nom] = m.predict(test.texte)
        res[f"Types + règles + annotations, {nom}"] = mesure(preds[nom])
    for k, v in res.items():
        print(f"{k:58s} exactitude {v['exactitude']:.2f} [{v['ic95'][0]:.2f} ; {v['ic95'][1]:.2f}]  F1 {v['f1_macro']:.2f}")

    # Fuite possible : un même office réécrit la même annonce. Plis aléatoires contre plis par créateur.
    d = types_seuls.reset_index(drop=True)
    fuite = {n: f1_score(d.y, cross_val_predict(clone(base), d.texte, d.y, cv=cv, groups=g), average="macro")
             for n, cv, g in [("plis aléatoires", KFold(5, shuffle=True, random_state=GRAINE), None),
                              ("plis par office", GroupKFold(5), d.createur.fillna("?"))]}
    print("types publiés seuls, F1 macro :", {k: round(v, 2) for k, v in fuite.items()})

    # Modèle retenu, réentraîné avec les 280 annotations, appliqué là où le type publié ne suffit pas.
    tout = pd.concat([complet, test.assign(y=test.categorie)])
    final = make_pipeline(vecteurs(), clone(MODELES["Régression logistique"]))
    final.fit(tout.texte, tout.y, logisticregression__sample_weight=np.r_[poids, np.full(len(test), 3.0)])
    proba = pd.DataFrame(final.predict_proba(e.texte), columns=final.classes_, index=e.index)
    e["categorie"], e["confiance"] = proba.idxmax(axis=1), proba.max(axis=1)
    e["origine"] = "modèle"
    par_le_type = e.cat_type.notna() & ~e.generique
    e.loc[par_le_type, ["categorie", "confiance", "origine"]] = np.c_[e.loc[par_le_type, "cat_type"],
                                                                      np.ones(par_le_type.sum()),
                                                                      ["type publié"] * par_le_type.sum()]
    humain = e.id_lieu.map(ann.set_index("id_lieu").categorie)
    e.loc[humain.notna(), "origine"] = "annotation"
    e["categorie"] = humain.fillna(e.categorie)
    e["libelle"] = e.categorie.map(CATEGORIES)
    e[["id_lieu", "categorie", "libelle", "origine"]].to_csv(ROOT / "data" / "processed" / "evenements.csv", index=False)
    print(e.origine.value_counts().to_dict(), e.libelle.value_counts().to_dict())

    # Lien entre le genre de l'événement et le profil de la gare (livrable : « selon les profils types »).
    profils = pd.read_csv(ROOT / "data" / "processed" / "profils_gares.csv", dtype={"uic": str})
    lg = con.execute("SELECT id_lieu, uic, distance_m FROM lieux_gares").df()
    proche = lg.sort_values("distance_m").drop_duplicates("id_lieu")     # une seule gare par événement
    x = e.merge(proche, on="id_lieu").merge(profils[["uic", "profil"]], on="uic")
    x = x[x.categorie != "X"]
    croise = pd.crosstab(x.profil, x.libelle)
    # ---------------------------------------------------------------- figures
    cats = [c for c in CATEGORIES if c in set(test.categorie)]
    y, p = test.categorie, preds["Régression logistique"]
    conf = confusion_matrix(y, p, labels=cats)
    noms = [CATEGORIES[c] for c in cats]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    ax.imshow(conf / conf.sum(axis=1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
    for i in range(len(cats)):
        for j in range(len(cats)):
            if conf[i, j]:
                ax.text(j, i, conf[i, j], ha="center", va="center",
                        color="white" if conf[i, j] / conf[i].sum() > 0.55 else ENCRE)
    ax.set_xticks(range(len(cats)), noms, rotation=35, ha="right")
    ax.set_yticks(range(len(cats)), [f"{n} ({k})" for n, k in zip(noms, conf.sum(axis=1))])
    ax.set_xlabel("Catégorie prédite")
    ax.set_ylabel("Catégorie annotée")
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURES / "evenements-confusion.png")

    f1 = f1_score(y, p, average=None, labels=cats, zero_division=0)
    sortie = {
        "n_evenements": len(e), "n_generiques": int(e.generique.sum()),
        "n_entrainement": {"types": len(types_seuls), "regles": len(regles), "annotations": len(reglage)},
        "n_test": len(test), "modeles": res, "fuite_f1": fuite,
        "par_categorie": {CATEGORIES[c]: {"n": int((y == c).sum()), "f1": float(f)} for c, f in zip(cats, f1)},
        "categories": e.libelle.value_counts().to_dict(), "origine": e.origine.value_counts().to_dict(),
        "croise": {"n": int(croise.to_numpy().sum()),
                   "effectifs": croise.to_dict("index")},
        "profils_types": {k: [CATEGORIES[c] for c in v] for k, v in PROFILS_TYPES.items()},
        "couverture": {k: int(e.categorie.isin(v).sum()) for k, v in PROFILS_TYPES.items()},
    }
    (RESULTATS / "evenements.json").write_text(json.dumps(sortie, ensure_ascii=False, indent=2))
    print({k: round(v["f1"], 2) for k, v in sortie["par_categorie"].items()})
    print(croise.to_string())
    print(sortie["couverture"])
    erreurs = test.assign(p=p)[lambda d: d.p != d.categorie]
    print(erreurs[["nom", "categorie", "p"]].to_string())


if __name__ == "__main__":
    main()
