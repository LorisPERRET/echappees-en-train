"""Ajoute à la base les résultats du livrable 3 utilisés par l'application.

Usage : python etl/profils.py   (après analysis/01_typologie.py, 02_pepites.py et 05_evenements.py)

Tables produites
    profils_gares  profil touristique de chaque gare AURA (typologie, analysis/01_typologie.py)
    pepites        gares « à découvrir » : beaucoup à voir, peu fréquentées (analysis/02_pepites.py)
    frequentation  voyageurs 2025 observés et prévus par le modèle, pour chaque gare (analysis/02_pepites.py)
    categories_evenements   genre de chaque événement (analysis/05_evenements.py)

L'application dessine une affiche par profil et signale les pépites. Sans ces tables (base construite
sans lancer les analyses), elle reste utilisable : les affiches prennent alors un style neutre.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, PROCESSED  # noqa: E402

FICHIERS = {
    "profils_gares": "SELECT uic::VARCHAR AS uic, profil FROM read_csv($f, all_varchar = true)",
    "pepites": "SELECT uic::VARCHAR AS uic FROM read_csv($f, all_varchar = true)",
    "frequentation": """SELECT uic::VARCHAR AS uic, voyageurs_2025::DOUBLE::BIGINT AS voyageurs_2025,
                               voyageurs_prevus::BIGINT AS voyageurs_prevus, visites_pied::INTEGER AS lieux_a_pied,
                               pepite::BOOLEAN AS pepite FROM read_csv($f, all_varchar = true)""",
    "categories_evenements": """SELECT id_lieu::VARCHAR AS id_lieu, categorie, libelle
                                FROM read_csv($f, all_varchar = true)""",
}
CSV = {t: PROCESSED / f"{'evenements' if t == 'categories_evenements' else t}.csv" for t in FICHIERS}
for f in CSV.values():
    if not f.exists():
        sys.exit(f"{f.name} manquant : lancer d'abord analysis/01_typologie.py, 02_pepites.py et 05_evenements.py")

# On écrit sur une copie remplacée d'un coup : une application ouverte sur la base (lecture seule)
# ne bloque pas la mise à jour et ne voit jamais une base à moitié écrite.
tmp = DB_PATH.with_suffix(".tmp")
shutil.copyfile(DB_PATH, tmp)
with duckdb.connect(str(tmp)) as con:
    for table, requete in FICHIERS.items():
        con.execute(f"CREATE OR REPLACE TABLE {table} AS {requete}", {"f": str(CSV[table])})
    comptes = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in FICHIERS}
os.replace(tmp, DB_PATH)
print(", ".join(f"{t} : {n}" for t, n in comptes.items()))
