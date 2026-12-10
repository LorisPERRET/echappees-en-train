"""Livrable 3 — Pré-traitement, analyse univariée puis bivariée de la table des 327 gares.

Usage : python analysis/04_exploration.py   (après 01_typologie.py, dont on reprend les profils)
Sorties : docs/figures/explo_*.png, docs/resultats/exploration.json
"""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from scipy import stats

from features import FIGURES, RESULTATS, ROOT, charger

plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
ENCRE, RAIL, GRIS = "#17324D", "#F2B705", "#5A6B7D"
DIVERGENT = LinearSegmentedColormap.from_list("div", ["#B8471E", "#F0F2F4", "#1D4E6B"])
GRAINE = 42

VARIABLES = {
    "voyageurs_2025": "Voyageurs 2025",
    "visites_5km": "Lieux à visiter à 5 km",
    "visites_pied": "Lieux à visiter à pied",
    "km5_hebergement": "Hébergements à 5 km",
    "km5_restauration": "Restaurants à 5 km",
    "trains_samedi": "Trains le samedi",
    "destinations_directes": "Destinations directes",
    "minutes_depuis_pole": "Minutes depuis un pôle",
}

df = charger()
df = df.merge(pd.read_csv(ROOT / "data" / "processed" / "profils_gares.csv", dtype={"uic": str})[["uic", "profil"]],
              on="uic", how="left")

# ------------------------------------------------------------------ univariée
def decrire(s: pd.Series) -> dict:
    s = s.dropna()
    q1, med, q3 = s.quantile([.25, .5, .75])
    haut = q3 + 1.5 * (q3 - q1)
    l = np.log10(s + 1)
    lq1, lq3 = l.quantile([.25, .75])
    return {"n": len(s), "zeros": int((s == 0).sum()), "moyenne": s.mean(), "ecart_type": s.std(), "q1": q1,
            "mediane": med, "q3": q3, "max": s.max(), "asymetrie": stats.skew(s), "asymetrie_log": stats.skew(l),
            "aberrants": int(((s > haut) | (s < q1 - 1.5 * (q3 - q1))).sum()),
            "aberrants_log": int(((l > lq3 + 1.5 * (lq3 - lq1)) | (l < lq1 - 1.5 * (lq3 - lq1))).sum()),
            "shapiro_p": stats.shapiro(s).pvalue, "shapiro_p_log": stats.shapiro(l).pvalue}


uni = {k: decrire(df[k]) for k in VARIABLES}
print(pd.DataFrame(uni).T.round(2).to_string())

fig, axes = plt.subplots(2, 4, figsize=(10, 4.4))
for j, k in enumerate(["voyageurs_2025", "visites_5km", "trains_samedi", "minutes_depuis_pole"]):
    s = df[k].dropna()
    axes[0, j].hist(s, bins=30, color=ENCRE, edgecolor="white", linewidth=.5)
    axes[0, j].set_title(VARIABLES[k], fontsize=9.5, loc="left", fontweight="bold")
    axes[0, j].axvline(s.median(), color=RAIL, lw=2)
    axes[1, j].hist(np.log10(s + 1), bins=30, color=GRIS, edgecolor="white", linewidth=.5)
    axes[1, j].axvline(np.log10(s.median() + 1), color=RAIL, lw=2)
    axes[1, j].set_xlabel("log10(x + 1)")
axes[0, 0].xaxis.set_major_formatter(lambda v, _: f"{v/1e6:.0f} M" if v else "0")
axes[0, 0].set_ylabel("Gares (valeurs brutes)")
axes[1, 0].set_ylabel("Gares (après log)")
fig.tight_layout()
fig.savefig(FIGURES / "explo_distributions.png")

# ------------------------------------------------------------------ bivariée : quantitatif × quantitatif
noms = list(VARIABLES)
rho = df[noms].corr(method="spearman")
couples = []
for i, a in enumerate(noms):
    for b in noms[i + 1:]:
        d = df[[a, b]].dropna()
        r, p = stats.spearmanr(d[a], d[b])
        couples.append({"a": a, "b": b, "n": len(d), "rho": r, "p": p})
couples = pd.DataFrame(couples).sort_values("p").reset_index(drop=True)
# Correction de Holm : 28 tests sur les mêmes gares.
couples["p_holm"] = np.minimum(1, np.maximum.accumulate(couples.p * (len(couples) - np.arange(len(couples)))))
print(couples.round(4).to_string())

fig, ax = plt.subplots(figsize=(6.2, 4.8))
ax.imshow(rho, cmap=DIVERGENT, vmin=-1, vmax=1)
for i in range(len(noms)):
    for j in range(len(noms)):
        ax.text(j, i, f"{rho.iloc[i, j]:.2f}".replace(".", ","), ha="center", va="center", fontsize=8,
                color="white" if abs(rho.iloc[i, j]) > .6 else "#161616")
ax.set_xticks(range(len(noms)), VARIABLES.values(), rotation=38, ha="right")
ax.set_yticks(range(len(noms)), VARIABLES.values())
ax.spines[:].set_visible(False)
ax.tick_params(length=0)
fig.tight_layout()
fig.savefig(FIGURES / "explo_correlations.png")

v = df[(df.voyageurs_2025 > 0)].copy()
fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
droites = {}
for ax, k in zip(axes, ["trains_samedi", "visites_5km"]):
    d = v[v[k].notna()]
    x, y = np.log10(d[k] + 1), np.log10(d.voyageurs_2025)
    reg = stats.linregress(x, y)
    droites[k] = {"pente": reg.slope, "r2": reg.rvalue ** 2, "n": len(d), "p": reg.pvalue}
    ax.scatter(x, y, s=14, color=ENCRE, alpha=.45, linewidths=0)
    g = np.linspace(x.min(), x.max(), 2)
    ax.plot(g, reg.intercept + reg.slope * g, color=RAIL, lw=2)
    ax.set_title(f"R² = {reg.rvalue**2:.2f}".replace(".", ","), fontsize=9.5, loc="left")
    ax.set_xlabel(f"{VARIABLES[k]}")
    t = [0, 1, 3, 10, 30, 100, 300]
    t = [a for a in t if np.log10(a + 1) <= x.max() + .1]
    ax.set_xticks([np.log10(a + 1) for a in t], t)
axes[0].set_yticks([1, 2, 3, 4, 5, 6, 7], ["10", "100", "1 000", "10 000", "100 000", "1 M", "10 M"])
axes[0].set_ylabel("Voyageurs 2025")
fig.tight_layout()
fig.savefig(FIGURES / "explo_nuages.png")

# Corrélation partielle : fréquentation et lieux, à desserte égale.
d = v[["voyageurs_2025", "visites_5km", "trains_samedi"]].dropna().rank()
resid = lambda a, b: a - np.poly1d(np.polyfit(b, a, 1))(b)
part = stats.pearsonr(resid(d.voyageurs_2025, d.trains_samedi), resid(d.visites_5km, d.trains_samedi))

# ------------------------------------------------------------------ bivariée : qualitatif × quantitatif
def kruskal(var: str, par: str) -> dict:
    d = df[[var, par]].dropna()
    groupes = [g[var].to_numpy() for _, g in d.groupby(par)]
    h, p = stats.kruskal(*groupes)
    return {"variable": var, "groupe": par, "n": len(d), "k": len(groupes), "H": h, "p": p,
            "epsilon2": h / (len(d) - 1)}


tests = [kruskal("voyageurs_2025", "profil"), kruskal("trains_samedi", "profil"),
         kruskal("minutes_depuis_pole", "profil"), kruskal("visites_5km", "dept"), kruskal("voyageurs_2025", "dept")]
print(pd.DataFrame(tests).round(4).to_string())

ordre = df.groupby("profil").voyageurs_2025.median().sort_values().index
fig, ax = plt.subplots(figsize=(7.2, 3.3))
bp = ax.boxplot([np.log10(df[(df.profil == p) & (df.voyageurs_2025 > 0)].voyageurs_2025) for p in ordre],
                orientation="horizontal", patch_artist=True, widths=.55, medianprops={"color": RAIL, "lw": 2},
                flierprops={"marker": "o", "ms": 3, "mfc": GRIS, "mec": "none"},
                whiskerprops={"color": GRIS}, capprops={"color": GRIS}, boxprops={"fc": ENCRE, "ec": ENCRE})
ax.set_yticks(range(1, len(ordre) + 1), [f"{p} ({(df.profil == p).sum()})" for p in ordre])
ax.set_xticks([2, 3, 4, 5, 6, 7], ["100", "1 000", "10 000", "100 000", "1 M", "10 M"])
ax.set_xlabel("Voyageurs 2025 (échelle log)")
fig.tight_layout()
fig.savefig(FIGURES / "explo_profils.png")

# ------------------------------------------------------------------ bivariée : qualitatif × qualitatif
croise = pd.crosstab(df.profil, df.dept)
chi2, _, ddl, attendus = stats.chi2_contingency(croise)
cramer = np.sqrt(chi2 / (croise.to_numpy().sum() * (min(croise.shape) - 1)))
# Beaucoup de cases attendues < 5 : la loi du chi² n'est plus fiable, on permute les étiquettes.
rng = np.random.default_rng(GRAINE)
tires = [stats.chi2_contingency(pd.crosstab(rng.permutation(df.profil), df.dept))[0] for _ in range(2000)]
p_perm = (1 + sum(t >= chi2 for t in tires)) / 2001
qq = {"chi2": chi2, "ddl": int(ddl), "cramer_v": cramer, "p_permutation": p_perm,
      "part_attendus_lt5": float((attendus < 5).mean())}
print(qq, "partielle", part)

(RESULTATS / "exploration.json").write_text(json.dumps({
    "n_gares": len(df), "manquants": {k: int(n) for k, n in df[noms].isna().sum().items()},
    "univariee": uni, "spearman": couples.to_dict("records"), "regressions": droites,
    "partielle_visites": {"r": part.statistic, "p": part.pvalue},
    "kruskal": tests, "profil_dept": qq,
}, ensure_ascii=False, indent=2, default=float))
