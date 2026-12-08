"""Table d'analyse : une ligne par gare AURA desservie, avec son offre touristique et sa desserte.

Utilisée par les analyses du livrable 3 (01_typologie, 02_pepites). Lecture seule sur la base.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "etl"))
from config import DB_PATH, RAYON_A_PIED_M, THEMES_VISITE  # noqa: E402

FIGURES = ROOT / "docs" / "figures"
RESULTATS = ROOT / "docs" / "resultats"
FIGURES.mkdir(parents=True, exist_ok=True)
RESULTATS.mkdir(parents=True, exist_ok=True)

# Samedi type hors vacances et hors travaux de fin d'année, couvert par les horaires SNCF.
SAMEDI_TYPE = date(2027, 1, 16)
# Grandes gares d'où partent la plupart des excursionnistes (aires urbaines > 400 000 hab.).
POLES = {"87723197": "Lyon Part-Dieu", "87747006": "Grenoble", "87734004": "Clermont-Ferrand",
         "87726000": "Saint-Étienne Châteaucreux"}

THEMES_COURTS = {
    "Musées & expositions": "musees", "Patrimoine": "patrimoine", "Nature & panoramas": "nature",
    "Randonnées & balades": "randos", "Activités & loisirs": "activites",
    "Terroir & savoir-faire": "terroir", "Événements": "evenements",
}


def charger() -> pd.DataFrame:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    themes = list(THEMES_VISITE)

    gares = con.execute("""
        SELECT g.uic, g.nom, g.lat, g.lon, g.dept, g.segment, g.voyageurs_2025
        FROM gares g WHERE g.in_aura AND EXISTS (SELECT 1 FROM dessertes d WHERE d.uic_o = g.uic)
    """).df()

    # Offre touristique : nombre de lieux par thème à pied (≤ 1,5 km) et à 5 km.
    offre = con.execute(f"""
        SELECT lg.uic, l.theme,
               count(*) FILTER (WHERE lg.distance_m <= {RAYON_A_PIED_M}) AS a_pied,
               count(*) AS a_5km
        FROM lieux_gares lg JOIN lieux l USING (id_lieu)
        GROUP BY ALL
    """).df()
    pied = offre.pivot_table(index="uic", columns="theme", values="a_pied", fill_value=0)
    km5 = offre.pivot_table(index="uic", columns="theme", values="a_5km", fill_value=0)
    cols = {}
    for t in themes:
        cols[f"pied_{THEMES_COURTS[t]}"] = pied.get(t, 0)
        cols[f"km5_{THEMES_COURTS[t]}"] = km5.get(t, 0)
    for t, court in (("Hébergement", "hebergement"), ("Restauration", "restauration")):
        cols[f"km5_{court}"] = km5.get(t, 0)
    offre_w = pd.DataFrame(cols).reset_index()

    # Desserte un samedi type : trains au départ, destinations directes, temps depuis le pôle le plus proche.
    desserte = con.execute("""
        WITH sam AS (
            SELECT d.* FROM dessertes d
            JOIN circulations c ON c.service_id = d.service_id AND c.date = $jour
        )
        SELECT uic_o AS uic, count(DISTINCT trip_id) AS trains_samedi, count(DISTINCT uic_d) AS destinations_directes
        FROM sam GROUP BY 1
    """, {"jour": SAMEDI_TYPE}).df()
    poles = con.execute("""
        SELECT d.uic_d AS uic, min(d.duree_min) AS minutes_depuis_pole
        FROM dessertes d JOIN circulations c ON c.service_id = d.service_id AND c.date = $jour
        WHERE list_contains($poles, d.uic_o)
        GROUP BY 1
    """, {"jour": SAMEDI_TYPE, "poles": list(POLES)}).df()
    con.close()

    df = (gares.merge(offre_w, on="uic", how="left").merge(desserte, on="uic", how="left")
               .merge(poles, on="uic", how="left"))
    num = [c for c in df.columns if c.startswith(("pied_", "km5_"))] + ["trains_samedi", "destinations_directes"]
    df[num] = df[num].fillna(0).astype(int)
    # Une gare peut porter deux codes UIC (ex. Saint-Gervais-Le Fayet) : on garde le plus desservi.
    df = df.sort_values("trains_samedi", ascending=False).drop_duplicates("nom").sort_values("nom")
    df = df.reset_index(drop=True)
    df["est_pole"] = df.uic.isin(POLES)
    df.loc[df.est_pole, "minutes_depuis_pole"] = 0
    df["direct_depuis_pole"] = df.minutes_depuis_pole.notna()
    df["visites_pied"] = df[[f"pied_{c}" for c in THEMES_COURTS.values()]].sum(axis=1)
    df["visites_5km"] = df[[f"km5_{c}" for c in THEMES_COURTS.values()]].sum(axis=1)
    return df


if __name__ == "__main__":
    d = charger()
    print(d.shape)
    print(d.describe().T.round(1).to_string())
