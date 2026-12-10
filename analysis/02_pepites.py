"""Livrable 3 — Analyse 2 : fréquentation des gares et « pépites méconnues » (apprentissage supervisé).

Question du défi : comment développer l'attractivité de destinations moins connues et accessibles en train ?
Idée : apprendre la fréquentation « normale » d'une gare à partir de sa desserte et de ce qu'il y a autour,
puis repérer les gares bien dotées en lieux à visiter, bien desservies, mais nettement moins fréquentées
que des gares comparables. Ce sont des destinations à mettre en avant dans l'application.

Cible : log10(voyageurs 2025). Le segment DRG (A/B/C) est exclu : il est défini à partir de la fréquentation.
Modèles comparés : moyenne (référence), Ridge, forêt aléatoire, gradient boosting.
Validation : 5 × 5 plis aléatoires, puis plis par département (généralisation à un territoire non vu).
Les résidus sont calculés hors échantillon (cross_val_predict) : une gare n'est jamais jugée par un modèle
qui l'a vue à l'entraînement.

Sorties : docs/figures/pepites_*.png, docs/resultats/pepites.json, data/processed/pepites.csv
"""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold, KFold, RepeatedKFold, cross_val_predict, cross_validate
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from features import FIGURES, RESULTATS, ROOT, THEMES_COURTS, charger

plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
ENCRE, RAIL, GRIS = "#17324D", "#F2B705", "#5A6B7D"
SEED = 42

df = charger()
df = df[df.voyageurs_2025.notna() & (df.voyageurs_2025 > 0)].reset_index(drop=True)
y = np.log10(df.voyageurs_2025.to_numpy())

# --------------------------------------------------------------------------- variables
X = pd.DataFrame({
    "trains_samedi": np.log1p(df.trains_samedi),
    "destinations_directes": df.destinations_directes,
    "minutes_depuis_pole": df.minutes_depuis_pole.fillna(240),  # pas de direct depuis un pôle : 4 h
    "sans_direct_pole": (~df.direct_depuis_pole).astype(int),
    "est_pole": df.est_pole.astype(int),
    **{f"lieux_{c}": np.log1p(df[f"km5_{c}"]) for c in THEMES_COURTS.values()},
    "lieux_a_pied": np.log1p(df.visites_pied),
    "hebergement": np.log1p(df.km5_hebergement),
    "restauration": np.log1p(df.km5_restauration),
})
LIBELLES = {"trains_samedi": "Trains au départ (samedi)", "destinations_directes": "Destinations directes",
            "minutes_depuis_pole": "Temps depuis le pôle le plus proche", "sans_direct_pole": "Pas de direct depuis un pôle",
            "est_pole": "Est un pôle", "lieux_a_pied": "Lieux à visiter à pied (1,5 km)", "hebergement": "Hébergements à 5 km",
            "restauration": "Restaurants à 5 km (densité urbaine)",
            **{f"lieux_{c}": f"Lieux « {c} » à 5 km" for c in THEMES_COURTS.values()}}

modeles = {
    "Moyenne (référence)": DummyRegressor(),
    "Ridge": make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-3, 3, 30))),
    "Forêt aléatoire": RandomForestRegressor(500, min_samples_leaf=3, max_features=0.5, random_state=SEED, n_jobs=-1),
    "Gradient boosting": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                                       min_samples_leaf=10, l2_regularization=1.0, random_state=SEED),
}

# --------------------------------------------------------------------------- évaluation
cv = RepeatedKFold(n_splits=5, n_repeats=5, random_state=SEED)
cv_dept = GroupKFold(n_splits=len(df.dept.unique()))
evals = []
for nom, m in modeles.items():
    r = cross_validate(m, X, y, cv=cv, scoring=("r2", "neg_mean_absolute_error"))
    rd = cross_validate(m, X, y, cv=cv_dept, groups=df.dept, scoring=("r2", "neg_mean_absolute_error"))
    evals.append({"modele": nom,
                  "r2": r["test_r2"].mean(), "r2_ecart_type": r["test_r2"].std(),
                  "mae_log10": -r["test_neg_mean_absolute_error"].mean(),
                  "r2_par_departement": rd["test_r2"].mean(),
                  "mae_log10_par_departement": -rd["test_neg_mean_absolute_error"].mean()})
evals = pd.DataFrame(evals)
evals["facteur_erreur_typique"] = 10 ** evals.mae_log10
# Parmi les modèles à moins de 0,02 de R² du meilleur, on retient celui qui généralise le mieux à un
# département jamais vu (robustesse spatiale) plutôt que le meilleur au centième près.
candidats = evals[(evals.modele != "Moyenne (référence)") & (evals.r2 >= evals.r2.max() - 0.02)]
meilleur = candidats.sort_values("r2_par_departement", ascending=False).modele.iloc[0]
modele = modeles[meilleur]

# --------------------------------------------------------------------------- résidus hors échantillon
# Moyenne de 5 répétitions de cross_val_predict pour lisser l'effet du découpage.
preds = np.mean([cross_val_predict(modele, X, y, cv=KFold(5, shuffle=True, random_state=SEED + i))
                 for i in range(5)], axis=0)
df["prevu_log10"] = preds
df["residu_log10"] = y - preds
df["ratio_observe_prevu"] = 10 ** df.residu_log10

# Importance par permutation, sur des plis tenus à l'écart.
imps = []
for tr, te in KFold(5, shuffle=True, random_state=SEED).split(X):
    m = modele.fit(X.iloc[tr], y[tr])
    pi = permutation_importance(m, X.iloc[te], y[te], n_repeats=20, random_state=SEED, scoring="r2")
    imps.append(pi.importances_mean)
importance = pd.Series(np.mean(imps, axis=0), index=X.columns).sort_values()

# --------------------------------------------------------------------------- pépites
# Une pépite est une vraie destination d'excursion :
#   - au moins PIED_MIN lieux à visiter à pied de la gare (l'offre à 5 km d'une halte de banlieue est
#     souvent celle de la grande ville voisine) ;
#   - à plus de DIST_POLE_KM d'un pôle (sinon c'est un quartier de Lyon, Grenoble…) ;
#   - desservie (≥ 6 trains un samedi) ;
#   - au moins deux fois moins fréquentée que prévu (résidu ≤ −0,3 en log10).
PIED_MIN, DIST_POLE_KM = 10, 15
poles = df[df.est_pole][["lat", "lon"]].to_numpy()
lat, lon = np.radians(df.lat.to_numpy())[:, None], np.radians(df.lon.to_numpy())[:, None]
plat, plon = np.radians(poles[:, 0])[None, :], np.radians(poles[:, 1])[None, :]
d = 2 * 6371 * np.arcsin(np.sqrt(np.sin((plat - lat) / 2) ** 2
                                 + np.cos(lat) * np.cos(plat) * np.sin((plon - lon) / 2) ** 2))
df["km_pole"] = d.min(axis=1)
seuil_offre = PIED_MIN
df["pepite"] = ((df.visites_pied >= PIED_MIN) & (df.km_pole > DIST_POLE_KM) & (df.trains_samedi >= 6)
                & (df.residu_log10 <= -0.3))
pepites = df[df.pepite].sort_values("residu_log10")

profils = pd.read_csv(ROOT / "data" / "processed" / "profils_gares.csv", dtype=str)
pepites = pepites.merge(profils[["uic", "profil"]], on="uic", how="left")

# --------------------------------------------------------------------------- figures
fig, ax = plt.subplots(figsize=(6, 5.2))
ax.scatter(df.prevu_log10, y, s=12, color="#A9C8E8", edgecolor="none", label="gares")
ax.scatter(df.prevu_log10[df.pepite], y[df.pepite.to_numpy()], s=26, color=RAIL, edgecolor=ENCRE, lw=0.6,
           label="pépites (≥ 2× moins fréquentées que prévu)")
lim = [y.min() - 0.2, y.max() + 0.2]
ax.plot(lim, lim, color=GRIS, lw=1)
ax.plot(lim, [v - 0.3 for v in lim], color=GRIS, lw=1, ls="--")
for r in pepites.head(8).itertuples():
    ax.annotate(r.nom.split(" - ")[0], (r.prevu_log10, np.log10(r.voyageurs_2025)), fontsize=7,
                xytext=(4, -3), textcoords="offset points")
ticks = range(int(np.floor(lim[0])), int(np.ceil(lim[1])) + 1)
def _court(t: int) -> str:
    v = 10 ** t
    return f"{v // 10**6} M" if v >= 10**6 else f"{v // 10**3} k" if v >= 10**3 else str(v)


ax.set_xticks(ticks, [_court(t) for t in ticks], fontsize=8)
ax.set_yticks(ticks, [_court(t) for t in ticks], fontsize=8)
ax.set_xlabel(f"voyageurs prévus ({meilleur.lower()}, hors échantillon)")
ax.set_ylabel("voyageurs observés en 2025")
ax.legend(fontsize=8, frameon=False, loc="upper left")
fig.tight_layout()
fig.savefig(FIGURES / "pepites_prevu_observe.png", bbox_inches="tight")

fig, ax = plt.subplots(figsize=(6.5, 4.5))
imp = importance[importance > 0.002]
ax.barh([LIBELLES[i] for i in imp.index], imp.values, color=ENCRE)
ax.set_xlabel("perte de R² quand la variable est permutée")
ax.set_title(f"Ce qui explique la fréquentation ({meilleur.lower()})", fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "pepites_importance.png")

fig, ax = plt.subplots(figsize=(6.5, 3))
e = evals.set_index("modele")
x = np.arange(len(e))
ax.bar(x - 0.2, e.r2, 0.4, yerr=e.r2_ecart_type, color=ENCRE, label="plis aléatoires (5 × 5)")
ax.bar(x + 0.2, e.r2_par_departement, 0.4, color=RAIL, label="un département laissé de côté")
ax.set_xticks(x, e.index, fontsize=8)
ax.set_ylabel("R² hors échantillon")
ax.axhline(0, color=GRIS, lw=0.8)
ax.legend(fontsize=8, frameon=False)
fig.tight_layout()
fig.savefig(FIGURES / "pepites_modeles.png")

# --------------------------------------------------------------------------- sorties
colonnes = ["uic", "nom", "profil", "voyageurs_2025", "prevu_log10", "ratio_observe_prevu", "visites_5km",
            "visites_pied", "trains_samedi", "minutes_depuis_pole", "km_pole"]
pepites[colonnes].to_csv(ROOT / "data" / "processed" / "pepites.csv", index=False)
df.assign(voyageurs_prevus=(10 ** df.prevu_log10).round().astype(int))[
    ["uic", "voyageurs_2025", "voyageurs_prevus", "visites_pied", "pepite"]].to_csv(
    ROOT / "data" / "processed" / "frequentation.csv", index=False)
resultats = {
    "n_gares": int(len(df)), "modele_retenu": meilleur,
    "evaluation": evals.round(3).to_dict(orient="records"),
    "importance_permutation": {LIBELLES[k]: round(float(v), 4) for k, v in importance.sort_values(ascending=False).items()},
    "criteres_pepite": {"lieux_a_pied_min": PIED_MIN, "distance_pole_km_min": DIST_POLE_KM,
                        "trains_samedi_min": 6, "residu_log10_max": -0.3},
    "n_pepites": int(len(pepites)),
    "pepites": [{"nom": r.nom, "profil": r.profil, "voyageurs_2025": int(r.voyageurs_2025),
                 "voyageurs_prevus": int(10 ** r.prevu_log10), "ratio": round(float(r.ratio_observe_prevu), 2),
                 "lieux_5km": int(r.visites_5km), "lieux_a_pied": int(r.visites_pied),
                 "trains_samedi": int(r.trains_samedi),
                 "minutes_depuis_pole": None if pd.isna(r.minutes_depuis_pole) else int(r.minutes_depuis_pole)}
                for r in pepites.itertuples()],
}
(RESULTATS / "pepites.json").write_text(json.dumps(resultats, indent=2, ensure_ascii=False))

print(evals.round(3).to_string(index=False))
print(f"\nModèle retenu : {meilleur}")
print(importance.sort_values(ascending=False).round(3).head(10).to_string())
print(f"\n{len(pepites)} pépites :")
print(pepites[["nom", "profil", "voyageurs_2025", "ratio_observe_prevu", "visites_pied", "trains_samedi",
               "minutes_depuis_pole", "km_pole"]].round(2).to_string(index=False))
