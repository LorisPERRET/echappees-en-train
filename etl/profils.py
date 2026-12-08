"""Ajoute à la base les résultats du livrable 3 utilisés par l'application.

Usage : python etl/profils.py   (après analysis/01_typologie.py et analysis/02_pepites.py)

Tables produites
    profils_gares  profil touristique de chaque gare AURA (typologie, analysis/01_typologie.py)
    pepites        gares « à découvrir » : beaucoup à voir, peu fréquentées (analysis/02_pepites.py)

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

profils, pepites = PROCESSED / "profils_gares.csv", PROCESSED / "pepites.csv"
for f in (profils, pepites):
    if not f.exists():
        sys.exit(f"{f.name} manquant : lancer d'abord analysis/01_typologie.py puis analysis/02_pepites.py")

# On écrit sur une copie remplacée d'un coup : une application ouverte sur la base (lecture seule)
# ne bloque pas la mise à jour et ne voit jamais une base à moitié écrite.
tmp = DB_PATH.with_suffix(".tmp")
shutil.copyfile(DB_PATH, tmp)
with duckdb.connect(str(tmp)) as con:
    con.execute("CREATE OR REPLACE TABLE profils_gares AS "
                "SELECT uic::VARCHAR AS uic, profil FROM read_csv($f, all_varchar = true)", {"f": str(profils)})
    con.execute("CREATE OR REPLACE TABLE pepites AS "
                "SELECT uic::VARCHAR AS uic FROM read_csv($f, all_varchar = true)", {"f": str(pepites)})
    n_p, n_x = (con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("profils_gares", "pepites"))
os.replace(tmp, DB_PATH)
print(f"profils_gares : {n_p} gares ; pepites : {n_x} gares")
