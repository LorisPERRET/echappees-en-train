"""Requêtes de l'application sur data/processed/escapades.duckdb.

C'est la couche « API » du pipeline (Miro, phase 5) : l'interface n'écrit jamais de SQL elle-même.
"""

from __future__ import annotations

import os
import sys
import time
import urllib.request
from datetime import date as Date
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "etl"))
from config import (DB_PATH, NOMS_SAUVEGARDE, RAYON_A_PIED_M, RAYON_LIEUX_M, THEME_DEFAUT,  # noqa: E402,F401
                    THEMES, THEMES_VISITE, TYPES_SAUVEGARDE)

TOUS_THEMES = tuple(t for t, _ in THEMES) + (THEME_DEFAUT,)

# Un lieu est « visible » un jour donné : toujours s'il n'est pas un événement,
# sinon seulement si une de ses périodes couvre ce jour.
_VISIBLE_LE = """(l.theme <> 'Événements' OR EXISTS (
    SELECT 1 FROM evenements e WHERE e.id_lieu = l.id_lieu AND $jour BETWEEN e.debut AND e.fin))"""


# En production (Streamlit Community Cloud), la base n'est pas dans le dépôt : elle est reconstruite
# chaque semaine par GitHub Actions et publiée comme fichier de release. L'adresse est donnée par la
# variable d'environnement ESCAPADES_DB_URL ; on retélécharge la base si elle a plus d'un jour.
DB_URL = os.environ.get("ESCAPADES_DB_URL")
DB_AGE_MAX_S = 24 * 3600


def _telecharger_base() -> None:
    if not DB_URL:
        return
    if DB_PATH.exists() and time.time() - DB_PATH.stat().st_mtime < DB_AGE_MAX_S:
        return
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = DB_PATH.with_suffix(".tmp")
    try:
        urllib.request.urlretrieve(DB_URL, tmp)
        os.replace(tmp, DB_PATH)  # remplacement atomique : une connexion ouverte garde l'ancienne base
    except OSError:
        tmp.unlink(missing_ok=True)
        if not DB_PATH.exists():
            raise


def connexion() -> duckdb.DuckDBPyConnection:
    _telecharger_base()
    return duckdb.connect(str(DB_PATH), read_only=True)


def hhmm(minutes: int | float | None) -> str | None:
    """Minutes depuis minuit (peut dépasser 24 h dans le GTFS) → « HH:MM »."""
    if minutes is None or pd.isna(minutes):
        return None
    m = int(minutes) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def gares_aura(con) -> pd.DataFrame:
    """Gares AURA ayant au moins un départ, pour l'autocomplétion (identifiant stable = UIC)."""
    return con.execute("""
        SELECT g.uic, g.nom, g.segment, g.lat, g.lon
        FROM gares g
        WHERE g.in_aura AND EXISTS (SELECT 1 FROM dessertes d WHERE d.uic_o = g.uic)
        ORDER BY g.nom
    """).df()


def periode_couverte(con) -> tuple[Date, Date]:
    return con.execute("SELECT min(date), max(date) FROM circulations").fetchone()


def destinations(con, uic: str, jour: Date, heure_min: int = 0, duree_max: int | None = None,
                 themes: tuple[str, ...] = THEMES_VISITE, distance_min_km: float = 10) -> pd.DataFrame:
    """Destinations AURA atteignables en train direct depuis `uic`, le jour `jour`,
    en partant à partir de `heure_min` (minutes depuis minuit).

    Pour chaque destination : le train qui arrive le plus tôt, le nombre de trains directs dans la
    journée après l'heure choisie, et le nombre de visites (thèmes `themes`, événements du jour
    compris) près de la gare d'arrivée. Les gares à moins de `distance_min_km` du départ (même
    agglomération) sont écartées : ce n'est pas une escapade. Une date sans circulation renvoie un
    tableau vide.
    """
    df = con.execute(f"""
        WITH dispo AS (
            SELECT d.*
            FROM dessertes d
            JOIN circulations c ON c.service_id = d.service_id AND c.date = $jour
            WHERE d.uic_o = $uic AND d.dep_min >= $heure AND d.distance_km >= $dmin
        ),
        classes AS (
            SELECT *, row_number() OVER (PARTITION BY uic_d ORDER BY arr_min, dep_min DESC) AS rang,
                      count(*)     OVER (PARTITION BY uic_d)                                AS trains_jour
            FROM dispo
        ),
        visites AS (
            SELECT lg.uic,
                   count(*) FILTER (WHERE lg.distance_m <= {RAYON_A_PIED_M})  AS visites_a_pied,
                   count(*)                                                   AS visites_5km,
                   count(*) FILTER (WHERE l.theme = 'Événements'
                                      AND lg.distance_m <= {RAYON_A_PIED_M})  AS evenements_jour
            FROM lieux_gares lg JOIN lieux l USING (id_lieu)
            WHERE list_contains($themes, l.theme) AND {_VISIBLE_LE}
            GROUP BY lg.uic
        )
        SELECT c.uic_d AS uic, g.nom, g.lat, g.lon,
               c.dep_min, c.arr_min, c.duree_min, c.mode, c.ligne, c.trains_jour, c.distance_km,
               coalesce(v.visites_a_pied, 0)  AS visites_a_pied,
               coalesce(v.visites_5km, 0)     AS visites_5km,
               coalesce(v.evenements_jour, 0) AS evenements_jour
        FROM classes c
        JOIN gares g ON g.uic = c.uic_d
        LEFT JOIN visites v ON v.uic = c.uic_d
        WHERE c.rang = 1 AND ($duree_max IS NULL OR c.duree_min <= $duree_max)
        ORDER BY c.duree_min
    """, {"uic": uic, "jour": jour, "heure": heure_min, "duree_max": duree_max,
          "themes": list(themes), "dmin": distance_min_km}).df()
    df["depart"] = df.dep_min.map(hhmm)
    df["arrivee"] = df.arr_min.map(hhmm)
    return df


def profils(con) -> pd.DataFrame:
    """Profil touristique et statut de « pépite » de chaque gare (résultats du livrable 3,
    ajoutés à la base par etl/profils.py). Tableau vide si la base a été construite sans eux."""
    tables = set(con.execute("SELECT table_name FROM information_schema.tables").df().table_name)
    if not {"profils_gares", "pepites"} <= tables:
        return pd.DataFrame({"uic": pd.Series(dtype=str), "profil": pd.Series(dtype=str),
                             "pepite": pd.Series(dtype=bool)})
    return con.execute("""
        SELECT p.uic, p.profil, x.uic IS NOT NULL AS pepite
        FROM profils_gares p LEFT JOIN pepites x USING (uic)
    """).df()


def photos(con) -> pd.DataFrame:
    """Photo de la commune de chaque gare AURA (Wikidata / Wikimedia Commons, ajoutée par etl/photos.py),
    avec son auteur, sa licence et sa page. Tableau vide si la base a été construite sans elles."""
    tables = set(con.execute("SELECT table_name FROM information_schema.tables").df().table_name)
    if "photos_communes" not in tables:
        return pd.DataFrame(columns=["uic", "image_url", "page_url", "auteur", "licence"], dtype=str)
    return con.execute("""
        SELECT g.uic, p.image_url, p.page_url, p.auteur, p.licence
        FROM gares g JOIN photos_communes p USING (codeinsee)
        WHERE g.in_aura
    """).df()


def trains(con, uic_o: str, uic_d: str, jour: Date, heure_min: int = 0) -> pd.DataFrame:
    """Tous les trains directs de `uic_o` vers `uic_d` le jour `jour` (aller ou retour)."""
    df = con.execute("""
        SELECT d.dep_min, d.arr_min, d.duree_min, d.mode, d.ligne
        FROM dessertes d
        JOIN circulations c ON c.service_id = d.service_id AND c.date = $jour
        WHERE d.uic_o = $o AND d.uic_d = $d AND d.dep_min >= $heure
        ORDER BY d.dep_min
    """, {"o": uic_o, "d": uic_d, "jour": jour, "heure": heure_min}).df()
    df["depart"] = df.dep_min.map(hhmm)
    df["arrivee"] = df.arr_min.map(hhmm)
    return df


def lieux_autour(con, uic: str, jour: Date, rayon_m: int = RAYON_LIEUX_M,
                 themes: tuple[str, ...] = THEMES_VISITE) -> pd.DataFrame:
    """Lieux autour d'une gare visibles le jour `jour`, du plus proche au plus loin
    (distance à vol d'oiseau, qui n'est pas une durée de marche)."""
    return con.execute(f"""
        SELECT l.id_lieu, l.nom, l.theme, l.type_libelle, lg.distance_m, l.adresse, l.code_postal,
               l.commune, l.description, l.classement, l.site_web, l.lat, l.lon, l.createur, l.date_maj
        FROM lieux_gares lg JOIN lieux l USING (id_lieu)
        WHERE lg.uic = $uic AND lg.distance_m <= $rayon
          AND list_contains($themes, l.theme) AND {_VISIBLE_LE}
        ORDER BY lg.distance_m
    """, {"uic": uic, "jour": jour, "rayon": rayon_m, "themes": list(themes)}).df()


def sources(con) -> pd.DataFrame:
    """Provenance et fraîcheur des données (affichées dans l'app)."""
    return con.execute("SELECT source, producer, licence, downloaded_at, url FROM sources ORDER BY source").df()
