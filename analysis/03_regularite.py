"""Livrable 3 — Analyse 3 : régularité des TER en Auvergne-Rhône-Alpes (série temporelle).

Question : peut-on dire à Léa à quel point son TER risque d'être en retard selon le mois de sa sortie ?
Limite des données ouvertes : la régularité TER n'est publiée que par région et par mois (pas par ligne
ni par train) ; le flux temps réel GTFS-RT n'a pas d'historique. L'analyse est donc régionale.

Étapes :
  1. Série mensuelle AURA depuis 2013 (avant la fusion de 2016 : moyenne Auvergne + Rhône-Alpes
     pondérée par les trains programmés).
  2. Saisonnalité (profil par mois) et chocs (grèves, Covid) repérés comme écarts au profil saisonnier.
  3. Prévision mensuelle : naïf saisonnier, moyenne saisonnière, et régression Ridge (mois + retards
     t-1 et t-12), évaluées sur les 24 derniers mois en origine glissante.

Sorties : docs/figures/regul_*.png, docs/resultats/regularite.json
"""

from __future__ import annotations

import json

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV

from features import DB_PATH, FIGURES, RESULTATS

plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.dpi": 150})
ENCRE, RAIL, GRIS = "#17324D", "#F2B705", "#5A6B7D"
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

con = duckdb.connect(str(DB_PATH), read_only=True)
brut = con.execute("SELECT * FROM regularite_ter").df()
con.close()

# --------------------------------------------------------------------------- 1. série mensuelle AURA
brut["circules"] = brut.nombre_de_trains_ayant_circule
brut["retard"] = brut.nombre_de_trains_en_retard_a_l_arrivee
s = (brut.groupby("date")[["nombre_de_trains_programmes", "circules", "nombre_de_trains_annules", "retard"]]
         .sum(min_count=1))
# Si la région fusionnée et les anciennes régions coexistent un même mois, on garde la région fusionnée.
fusion = brut[brut.region == "Auvergne-Rhône-Alpes"].set_index("date")
for col in s.columns:
    src = {"circules": "circules", "retard": "retard"}.get(col, col)
    s.loc[fusion.index, col] = fusion[src]
s = s.dropna(subset=["circules", "retard"])
s = s[s.circules > 0]
s["regularite"] = 100 * (1 - s.retard / s.circules)
s["annulation"] = 100 * s.nombre_de_trains_annules / s.nombre_de_trains_programmes
s.index = pd.PeriodIndex(s.index, freq="M")
s = s.sort_index()
s["mois"] = s.index.month
s["annee"] = s.index.year

# --------------------------------------------------------------------------- 2. saisonnalité et chocs
hors_covid = s[~s.annee.isin([2020])]
profil = hors_covid.groupby("mois").regularite.agg(["median", lambda x: x.quantile(0.25), lambda x: x.quantile(0.75)])
profil.columns = ["mediane", "q1", "q3"]
s["ecart_saison"] = s.regularite - s.mois.map(profil.mediane)
chocs = s.sort_values("ecart_saison").head(8)[["regularite", "annulation", "ecart_saison"]]

fig, ax = plt.subplots(figsize=(10, 3.2))
ax.plot(s.index.to_timestamp(), s.regularite, color=ENCRE, lw=1.2)
ax.fill_between(s.index.to_timestamp(), s.regularite, s.regularite.min() - 1, color="#A9C8E8", alpha=0.3)
for p, r in chocs.head(5).iterrows():
    ax.annotate(f"{MOIS[p.month - 1]} {p.year}", (p.to_timestamp(), r.regularite), fontsize=7,
                xytext=(0, -12), textcoords="offset points", ha="center", color=GRIS)
ax.set_ylabel("trains à l'heure (%)")
ax.set_title("Régularité mensuelle des TER en Auvergne-Rhône-Alpes (avant 2016 : Auvergne + Rhône-Alpes)",
             fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "regul_serie.png")

fig, ax = plt.subplots(figsize=(7, 3))
x = np.arange(1, 13)
ax.fill_between(x, profil.q1, profil.q3, color="#A9C8E8", alpha=0.6, label="50 % des années")
ax.plot(x, profil.mediane, marker="o", color=ENCRE, label="médiane")
ax.set_xticks(x, MOIS, fontsize=8)
ax.set_ylabel("trains à l'heure (%)")
ax.legend(fontsize=8, frameon=False)
ax.set_title("Profil saisonnier (2013-2026, hors 2020)", fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "regul_saison.png")

# --------------------------------------------------------------------------- 3. prévision
def variables(df: pd.DataFrame) -> pd.DataFrame:
    X = pd.get_dummies(df.mois, prefix="m").astype(float)
    X["lag1"] = df.regularite.shift(1)
    X["lag12"] = df.regularite.shift(12)
    X["covid"] = df.annee.eq(2020).astype(float)
    return X


X_all = variables(s)
ok = X_all.notna().all(axis=1)
test = s.index[-24:]
erreurs = {"Naïf saisonnier (même mois l'an dernier)": [], "Moyenne du mois (années passées)": [],
           "Ridge (mois + t-1 + t-12)": []}
prev_ridge = {}
for p in test:
    passe = s.index < p
    vrai = s.loc[p, "regularite"]
    erreurs["Naïf saisonnier (même mois l'an dernier)"].append(abs(vrai - s.loc[p - 12, "regularite"]))
    hist = s[passe & (s.mois == p.month) & (s.annee != 2020)].regularite
    erreurs["Moyenne du mois (années passées)"].append(abs(vrai - hist.mean()))
    train = passe & ok.to_numpy()
    m = RidgeCV(alphas=np.logspace(-2, 3, 20)).fit(X_all[train], s.regularite[train])
    prev_ridge[p] = float(m.predict(X_all.loc[[p]])[0])
    erreurs["Ridge (mois + t-1 + t-12)"].append(abs(vrai - prev_ridge[p]))
mae = {k: round(float(np.mean(v)), 2) for k, v in erreurs.items()}

fig, ax = plt.subplots(figsize=(8, 3))
t = [p.to_timestamp() for p in test]
ax.plot(t, s.loc[test, "regularite"], color=ENCRE, marker="o", ms=3, label="observé")
ax.plot(t, [prev_ridge[p] for p in test], color=RAIL, marker="o", ms=3, label="prévu (Ridge, un mois à l'avance)")
ax.set_ylabel("trains à l'heure (%)")
ax.legend(fontsize=8, frameon=False)
ax.set_title(f"Prévision sur les 24 derniers mois : erreur moyenne {mae['Ridge (mois + t-1 + t-12)']} points",
             fontsize=10)
fig.tight_layout()
fig.savefig(FIGURES / "regul_prevision.png")

# Corrélation entre annulations et régularité (les mauvais mois cumulent les deux).
corr = float(s[["regularite", "annulation"]].corr().iloc[0, 1])

resultats = {
    "periode": [str(s.index.min()), str(s.index.max())], "n_mois": int(len(s)),
    "regularite_moyenne": round(float(s.regularite.mean()), 1),
    "regularite_12_derniers_mois": round(float(s.regularite.iloc[-12:].mean()), 1),
    "profil_saisonnier_mediane": {MOIS[m - 1]: round(float(v), 1) for m, v in profil.mediane.items()},
    "meilleur_mois": MOIS[int(profil.mediane.idxmax()) - 1], "pire_mois": MOIS[int(profil.mediane.idxmin()) - 1],
    "chocs": [{"mois": f"{MOIS[p.month - 1]} {p.year}", "regularite": round(float(r.regularite), 1),
               "annulation": round(float(r.annulation), 1), "ecart_au_mois_type": round(float(r.ecart_saison), 1)}
              for p, r in chocs.iterrows()],
    "correlation_regularite_annulation": round(corr, 2),
    "mae_prevision_24_mois": mae,
}
(RESULTATS / "regularite.json").write_text(json.dumps(resultats, indent=2, ensure_ascii=False))
print(json.dumps(resultats, indent=2, ensure_ascii=False))
