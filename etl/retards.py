"""Ajoute à la base le retard moyen des trains, liaison par liaison.

Usage : python etl/retards.py   (après etl/build.py)

Source : « Retards observés des trains SNCF, train par train et arrêt par arrêt » (Train Nomade, d'après le
temps réel SNCF Voyageurs, ODbL). Un fichier par jour pour toute la France ; on ne garde que les arrêts
d'Auvergne-Rhône-Alpes, dans data/raw/retards/, pour ne télécharger que les jours manquants.

Ce que mesure le retard
    Le dernier retard connu à l'arrivée, pour les arrêts dont le passage est constaté. La SNCF l'annonce par
    pas de 5 minutes : un train annoncé à l'heure peut donc avoir une ou deux minutes de retard.
    Une avance compte pour 0 ; un retard est plafonné à 2 h, car une panne du flux peut figer une valeur.

Table produite
    retards  uic_o, uic_d, trains (nombre de trains observés), retard_moyen_min, part_retard (5 min ou plus)

Le service est tenu par un tiers : s'il ne répond pas, on garde les jours déjà téléchargés ; sans aucun jour,
la table n'est pas créée et l'application n'affiche pas de retard.
"""

from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

import duckdb
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, FENETRE_RETARDS_J, RAW, RETARD_PLAFOND_MIN, TRAINS_MIN_RETARD  # noqa: E402

API = "https://api.trainnomade.fr/donnees/v1/retards/"
PAGE = "https://www.data.gouv.fr/datasets/retards-observes-des-trains-sncf-train-par-train-et-arret-par-arret"
CACHE = RAW / "retards"
PAUSE_S = 2            # le service refuse les rafales (erreur 429)
ECART_MAX_POINTS = 5   # écart toléré avec la régularité officielle des TER de la région

session = requests.Session()
session.headers["User-Agent"] = "open-data-client/1.0"


def lire(url: str) -> requests.Response:
    for essai in range(4):
        r = session.get(url, timeout=120)
        if r.status_code != 429:
            r.raise_for_status()
            return r
        attente = r.headers.get("Retry-After", "")
        time.sleep(min(int(attente), 120) if attente.isdigit() else 30 * (essai + 1))
    r.raise_for_status()
    return r


def telecharger() -> None:
    """Complète le cache avec les derniers jours publiés et retire ceux sortis de la fenêtre."""
    CACHE.mkdir(parents=True, exist_ok=True)
    jours = [f["date"] for f in lire(API + "index.json").json()["fichiers"]][-FENETRE_RETARDS_J:]
    for f in CACHE.glob("*.parquet"):
        if f.stem < jours[0]:
            f.unlink()
    tmp = CACHE / "jour.csv"
    with duckdb.connect(str(DB_PATH), read_only=True) as con:
        for jour in jours:
            dest = CACHE / f"{jour}.parquet"
            if dest.exists():
                continue
            tmp.write_bytes(lire(f"{API}{jour}.csv").content)
            con.execute(f"""COPY (SELECT * FROM read_csv('{tmp}', all_varchar = true)
                                  WHERE gare_uic IN (SELECT uic FROM gares WHERE in_aura))
                            TO '{dest}.part' (FORMAT parquet)""")
            os.replace(f"{dest}.part", dest)
            print(f"  {jour}", flush=True)
            time.sleep(PAUSE_S)
    tmp.unlink(missing_ok=True)


try:
    telecharger()
except (requests.RequestException, duckdb.Error) as exc:
    print(f"Téléchargement interrompu : {exc}")

jours = sorted(f.stem for f in CACHE.glob("*.parquet"))
if not jours:
    sys.exit("retards : aucun jour disponible, table non créée")  # le workflow tolère cet échec

# Écriture sur une copie remplacée d'un coup (voir etl/profils.py).
tmp_db = DB_PATH.with_suffix(".tmp")
shutil.copyfile(DB_PATH, tmp_db)
con = duckdb.connect(str(tmp_db))
con.execute(f"""
    CREATE TEMP TABLE arrets AS
    SELECT DISTINCT ON (date, train, origine_uic, destination_uic, gare_uic)
           date, train, origine_uic, destination_uic, gare_uic, categorie, ordre::INTEGER AS ordre,
           'oui' IN (train_supprime, arret_supprime) AS supprime,
           passage_constate = 'oui' AS constate,
           least(greatest(try_cast(retard_arrivee_s AS DOUBLE) / 60, 0), {RETARD_PLAFOND_MIN}) AS retard_min
    FROM read_parquet('{CACHE}/*.parquet')
    ORDER BY ordre
""")

# Contrôle : au terminus, la part de TER à l'heure (moins de 6 min) doit ressembler à celle que publie la SNCF.
observe, = con.execute("""SELECT 100 * avg((retard_min < 6)::INTEGER) FROM arrets
                          WHERE gare_uic = destination_uic AND constate AND NOT supprime AND retard_min IS NOT NULL
                            AND categorie IN ('regionalRail', 'interregionalRail')""").fetchall()[0]
officiel, = con.execute("""SELECT avg(taux_de_regularite) FROM (SELECT taux_de_regularite FROM regularite_ter
                           WHERE region = 'Auvergne-Rhône-Alpes' ORDER BY date DESC LIMIT 12)""").fetchall()[0]
print(f"TER à l'heure au terminus : {observe:.1f} % observés, {officiel:.1f} % selon la SNCF (12 derniers mois)")
if abs(observe - officiel) > ECART_MAX_POINTS:
    con.close()
    tmp_db.unlink()
    sys.exit("retards : trop loin de la régularité officielle, table non créée")

con.execute(f"""
    CREATE OR REPLACE TABLE retards AS
    SELECT a.gare_uic AS uic_o, b.gare_uic AS uic_d, count(*) AS trains,
           avg(b.retard_min) AS retard_moyen_min, avg((b.retard_min >= 5)::INTEGER) AS part_retard
    FROM arrets a
    JOIN arrets b USING (date, train, origine_uic, destination_uic)
    JOIN (SELECT DISTINCT uic_o, uic_d FROM dessertes) d ON d.uic_o = a.gare_uic AND d.uic_d = b.gare_uic
    WHERE a.ordre < b.ordre AND NOT a.supprime AND NOT b.supprime AND b.constate AND b.retard_min IS NOT NULL
    GROUP BY ALL HAVING count(*) >= {TRAINS_MIN_RETARD}
""")
con.execute("DELETE FROM sources WHERE source = 'Retards des trains'")
con.execute("INSERT INTO sources VALUES ('Retards des trains', 'retards/', ?, 'Train Nomade (trainnomade.fr), d''après le "
            "temps réel SNCF Voyageurs', 'ODbL', ?, ?)",
            [PAGE, sum(f.stat().st_size for f in CACHE.glob("*.parquet")), time.strftime("%Y-%m-%dT%H:%M:%S")])
n, = con.execute("SELECT count(*) FROM retards").fetchall()[0]
possibles, = con.execute("SELECT count(*) FROM (SELECT DISTINCT uic_o, uic_d FROM dessertes)").fetchall()[0]
con.close()
os.replace(tmp_db, DB_PATH)
print(f"retards : {n} liaisons sur {possibles}, {len(jours)} jours observés du {jours[0]} au {jours[-1]}")
