"""Livrable 3 — Analyse 1 : typologie touristique des gares AURA (apprentissage non supervisé).

Question : quels grands profils de destinations trouve-t-on autour des gares de la région ?

Méthode en deux niveaux (le volume d'offre écrase la composition si on mélange les deux) :
  1. Volume : les gares avec moins de SEUIL lieux à visiter à 5 km forment la classe « Offre limitée ».
  2. Composition : pour les autres, part de chaque thème dans l'offre à 5 km → standardisation →
     k-means. k est choisi par la silhouette, sous contrainte de stabilité (indice de Rand ajusté
     moyen ≥ 0,65 sur 50 rééchantillonnages bootstrap). Contrôle par une CAH de Ward.
Une première version sur log(1 + comptages) bruts a été écartée (silhouette 0,20, classes = volume).

Sorties : docs/figures/typo_*.png, docs/resultats/typologie.json, data/processed/profils_gares.csv
"""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score,
                             silhouette_score)
from sklearn.preprocessing import StandardScaler

from features import FIGURES, RESULTATS, ROOT, THEMES_COURTS, charger

plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
ENCRE, RAIL, GRIS = "#17324D", "#F2B705", "#5A6B7D"
SEED, SEUIL, STABILITE_MIN = 42, 15, 0.65

VARIABLES = [f"km5_{c}" for c in THEMES_COURTS.values()]
LIBELLES = {"km5_musees": "Musées", "km5_patrimoine": "Patrimoine", "km5_nature": "Nature",
            "km5_randos": "Randonnées", "km5_activites": "Activités", "km5_terroir": "Terroir",
            "km5_evenements": "Événements"}

df = charger()
df["offre_5km"] = df[VARIABLES].sum(axis=1)
dotees = df[df.offre_5km >= SEUIL].copy()
parts = dotees[VARIABLES].div(dotees.offre_5km, axis=0)
X = StandardScaler().fit_transform(parts.to_numpy())


def stabilite(X: np.ndarray, k: int, n: int = 50) -> list[float]:
    ref = KMeans(k, n_init=50, random_state=SEED).fit(X).labels_
    rng = np.random.default_rng(SEED)
    out = []
    for _ in range(n):
        idx = rng.choice(len(X), len(X), replace=True)
        lab = KMeans(k, n_init=20, random_state=int(rng.integers(1_000_000))).fit(X[idx]).labels_
        out.append(adjusted_rand_score(ref[idx], lab))
    return out


# --------------------------------------------------------------------------- choix de k
scores = []
for k in range(2, 9):
    km = KMeans(k, n_init=50, random_state=SEED).fit(X)
    scores.append({"k": k, "inertie": km.inertia_, "silhouette": silhouette_score(X, km.labels_),
                   "calinski_harabasz": calinski_harabasz_score(X, km.labels_),
                   "davies_bouldin": davies_bouldin_score(X, km.labels_),
                   "stabilite_ari": float(np.mean(stabilite(X, k, 30)))})
scores = pd.DataFrame(scores)
candidats = scores[(scores.k >= 3) & (scores.stabilite_ari >= STABILITE_MIN)]
k = int(candidats.sort_values("silhouette", ascending=False).k.iloc[0])

fig, axes = plt.subplots(1, 4, figsize=(12, 2.8))
for ax, col, titre in zip(axes, ["inertie", "silhouette", "davies_bouldin", "stabilite_ari"],
                          ["Inertie (coude)", "Silhouette ↑", "Davies-Bouldin ↓", "Stabilité bootstrap (ARI) ↑"]):
    ax.plot(scores.k, scores[col], marker="o", color=ENCRE)
    ax.axvline(k, color=RAIL, lw=2, zorder=0)
    if col == "stabilite_ari":
        ax.axhline(STABILITE_MIN, color=GRIS, ls="--", lw=1)
    ax.set_title(titre, fontsize=10)
    ax.set_xlabel("k")
fig.tight_layout()
fig.savefig(FIGURES / "typo_choix_k.png")

# --------------------------------------------------------------------------- modèle retenu
km = KMeans(k, n_init=100, random_state=SEED).fit(X)
labels = km.labels_
ari_boot = stabilite(X, k, 50)
ari_cah = adjusted_rand_score(labels, AgglomerativeClustering(n_clusters=k, linkage="ward").fit(X).labels_)
centres = pd.DataFrame(km.cluster_centers_, columns=VARIABLES)
parts_moyennes = parts.groupby(labels).mean()

# Nom = les deux thèmes les plus sur-représentés (écart standardisé au centre).
NOMS_THEMES = {"km5_musees": "musées", "km5_patrimoine": "patrimoine", "km5_nature": "nature",
               "km5_randos": "randonnée", "km5_activites": "activités", "km5_terroir": "terroir",
               "km5_evenements": "événements"}
# Noms explicites selon le thème le plus sur-représenté (relus à la main sur les exemples de gares).
NOMS_PROFILS = {"km5_activites": "Montagne et activités", "km5_nature": "Villes vertes (parcs, culture)",
                "km5_musees": "Métropole culturelle", "km5_terroir": "Terroir et savoir-faire",
                "km5_randos": "Randonnée", "km5_patrimoine": "Patrimoine et villes historiques",
                "km5_evenements": "Animation et événements"}
noms = {}
for c in range(k):
    top = centres.loc[c].sort_values(ascending=False)
    a, b = top.index[:2]
    nom = NOMS_PROFILS.get(a)
    if nom is None or nom in noms.values():  # thème déjà pris : nom générique à deux thèmes
        nom = f"Dominante {NOMS_THEMES[a]} et {NOMS_THEMES[b]}"
    noms[c] = nom
dotees["profil"] = [noms[c] for c in labels]
df = df.merge(dotees[["uic", "profil"]], on="uic", how="left")
df["profil"] = df.profil.fillna("Offre limitée")

ordre = list(dict.fromkeys([noms[c] for c in centres.max(axis=1).sort_values(ascending=False).index]))
ordre_c = [c for n in ordre for c in range(k) if noms[c] == n]
couleurs = dict(zip(ordre + ["Offre limitée"],
                    ["#2F7D4F", "#6B4C9A", "#C77700", "#0B4F8A", "#9B2F4E", "#6E8B1E", "#1F6FB2", "#B8C2CC"]))
effectifs = df.profil.value_counts()

# --------------------------------------------------------------------------- figures
fig, ax = plt.subplots(figsize=(8, 0.6 * k + 1.3))
im = ax.imshow(centres.loc[ordre_c].to_numpy(), cmap="RdBu_r", vmin=-2, vmax=2, aspect="auto")
ax.set_xticks(range(len(VARIABLES)), [LIBELLES[v] for v in VARIABLES], rotation=30, ha="right")
ax.set_yticks(range(k), [f"{noms[c]} ({effectifs[noms[c]]})" for c in ordre_c])
for i, c in enumerate(ordre_c):
    for j, v in enumerate(VARIABLES):
        ax.text(j, i, f"{parts_moyennes.loc[c, v]:.0%}", ha="center", va="center", fontsize=8,
                color="white" if abs(centres.loc[c, v]) > 1.2 else ENCRE)
fig.colorbar(im, ax=ax, label="écart standardisé", shrink=0.8)
ax.set_title("Composition moyenne de l'offre à 5 km par profil (couleur : sur/sous-représentation)", fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "typo_centres.png")

pca = PCA(2, random_state=SEED).fit(X)
P = pca.transform(X)
fig, ax = plt.subplots(figsize=(7, 5))
for c in ordre_c:
    m = labels == c
    ax.scatter(P[m, 0], P[m, 1], s=18, color=couleurs[noms[c]], label=noms[c], alpha=0.85)
for j, v in enumerate(VARIABLES):
    ax.annotate("", xy=(pca.components_[0, j] * 3.5, pca.components_[1, j] * 3.5), xytext=(0, 0),
                arrowprops=dict(arrowstyle="->", color=GRIS))
    ax.text(pca.components_[0, j] * 3.9, pca.components_[1, j] * 3.9, LIBELLES[v], fontsize=8, color=GRIS)
ax.set_xlabel(f"Axe 1 ({pca.explained_variance_ratio_[0]:.0%} de la variance)")
ax.set_ylabel(f"Axe 2 ({pca.explained_variance_ratio_[1]:.0%})")
ax.legend(fontsize=8, frameon=False, loc="best")
ax.set_title("Gares dotées (≥ 15 lieux à 5 km) dans le plan de l'ACP", fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "typo_acp.png")

fig, ax = plt.subplots(figsize=(6.5, 6))
for p in ["Offre limitée"] + ordre:
    m = df.profil == p
    ax.scatter(df.lon[m], df.lat[m], s=10 + df.visites_pied[m] ** 0.8, color=couleurs[p], label=f"{p} ({m.sum()})",
               alpha=0.9, edgecolor="white", linewidth=0.4, zorder=1 if p == "Offre limitée" else 2)
for nom in ("Lyon Part Dieu", "Grenoble", "Clermont-Ferrand", "Annecy", "Chamonix-Mont-Blanc", "Valence",
            "Saint-Étienne Châteaucreux", "Aurillac", "Le Puy-en-Velay", "Chambéry - Challes-les-Eaux", "Vichy"):
    m = df.nom == nom
    if m.any():
        ax.annotate(nom.split(" - ")[0], (df.lon[m].iloc[0], df.lat[m].iloc[0]), fontsize=7,
                    xytext=(3, 3), textcoords="offset points")
ax.set_aspect(1 / np.cos(np.radians(45.7)))
ax.set_xlabel("longitude")
ax.set_ylabel("latitude")
ax.legend(fontsize=7, frameon=False, loc="lower left")
ax.set_title("Profil touristique des gares d'Auvergne-Rhône-Alpes", fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "typo_carte.png", bbox_inches="tight")

# --------------------------------------------------------------------------- sorties
exemples = {p: df[df.profil == p].sort_values("offre_5km", ascending=False).nom.head(6).tolist()
            for p in ordre + ["Offre limitée"]}
resultats = {
    "n_gares": int(len(df)), "seuil_offre": SEUIL, "n_dotees": int(len(dotees)),
    "variables": [LIBELLES[v] for v in VARIABLES], "k": k,
    "scores_k": scores.round(3).to_dict(orient="records"),
    "silhouette": round(float(silhouette_score(X, labels)), 3),
    "ari_kmeans_vs_cah_ward": round(float(ari_cah), 3),
    "ari_bootstrap_moyen": round(float(np.mean(ari_boot)), 3),
    "ari_bootstrap_p10": round(float(np.percentile(ari_boot, 10)), 3),
    "variance_acp": [round(float(v), 3) for v in pca.explained_variance_ratio_],
    "profils": [{"profil": p, "gares": int(effectifs[p]),
                 "parts_moyennes": ({LIBELLES[v]: round(float(parts_moyennes.loc[c, v]), 3) for v in VARIABLES}
                                    if p != "Offre limitée" else None),
                 "mediane_lieux_5km": float(df[df.profil == p].offre_5km.median()),
                 "mediane_voyageurs_2025": float(df[df.profil == p].voyageurs_2025.median()),
                 "exemples": exemples[p]}
                for p, c in list(zip(ordre, ordre_c)) + [("Offre limitée", None)]],
}
(RESULTATS / "typologie.json").write_text(json.dumps(resultats, indent=2, ensure_ascii=False))
df[["uic", "nom", "profil"]].to_csv(ROOT / "data" / "processed" / "profils_gares.csv", index=False)

print(scores.round(3).to_string(index=False))
print(f"\nk = {k} ; silhouette {resultats['silhouette']} ; ARI vs CAH {resultats['ari_kmeans_vs_cah_ward']} ; "
      f"ARI bootstrap {resultats['ari_bootstrap_moyen']} (p10 {resultats['ari_bootstrap_p10']}) ; "
      f"ACP {resultats['variance_acp']}")
print(parts_moyennes.loc[ordre_c].rename(columns=LIBELLES).round(2).assign(profil=ordre).to_string())
for p in ordre + ["Offre limitée"]:
    print(f"{p} ({effectifs[p]}) : {', '.join(exemples[p])}")
