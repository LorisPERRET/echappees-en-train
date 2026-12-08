"""Exploration des données brutes (Phase 0) : volumes, qualité, jointures, faisabilité.

Usage : python analysis/00_exploration.py
Les chiffres produits alimentent docs/bilan-faisabilite.md.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import duckdb
import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
ARA_DEPTS = {"01", "03", "07", "15", "26", "38", "42", "43", "63", "69", "73", "74"}
L93 = 2154  # Lambert 93, en mètres
JOUR_TYPE = "20261215"  # un mardi hors vacances, couvert par le GTFS
ORIGINES_TEST = {"87734004": "Clermont-Ferrand", "87723197": "Lyon Part-Dieu"}


def titre(t: str) -> None:
    print(f"\n{'=' * 70}\n{t}\n{'=' * 70}")


# ---------------------------------------------------------------- gares
titre("1. Gares de voyageurs")
gares = pd.read_csv(RAW / "gares-de-voyageurs.csv", sep=";", dtype=str, encoding="utf-8-sig")
print(f"{len(gares)} gares — colonnes : {list(gares.columns)}")
print("Segments DRG :", gares["segment_drg"].value_counts(dropna=False).to_dict())
print("codes_uic multiples :", gares["codes_uic"].str.contains(r"[;,]", na=False).sum(),
      "| manquants :", gares["codes_uic"].isna().sum(),
      "| position manquante :", gares["position_geographique"].isna().sum())
latlon = gares["position_geographique"].str.split(",", expand=True).astype(float)
gares["lat"], gares["lon"] = latlon[0], latlon[1]
gares["dept"] = gares["codeinsee"].str[:2]
gares_ara = gares[gares["dept"].isin(ARA_DEPTS)].copy()
print(f"Gares en Auvergne-Rhône-Alpes : {len(gares_ara)}",
      gares_ara["segment_drg"].value_counts().to_dict())
g_ara = gpd.GeoDataFrame(gares_ara, geometry=gpd.points_from_xy(gares_ara.lon, gares_ara.lat), crs=4326).to_crs(L93)

# ---------------------------------------------------------------- GTFS
titre("2. GTFS SNCF")
con = duckdb.connect()
z = zipfile.ZipFile(RAW / "sncf-gtfs.zip")
tmp = ROOT / "data" / "processed" / "_gtfs"
tmp.mkdir(parents=True, exist_ok=True)
for f in ["routes.txt", "trips.txt", "stop_times.txt", "stops.txt", "calendar_dates.txt", "feed_info.txt"]:
    z.extract(f, tmp)
    con.execute(f"CREATE VIEW {f[:-4]} AS SELECT * FROM read_csv('{tmp / f}', all_varchar=true, header=true)")
print(con.execute("SELECT feed_start_date, feed_end_date, feed_version FROM feed_info").fetchall())
print(con.execute("""SELECT route_type, count(*) n_routes FROM routes GROUP BY 1 ORDER BY 1""").fetchall(),
      "(2 = train, 3 = car)")
print("trips :", con.execute("SELECT count(*) FROM trips").fetchone()[0],
      "| stop_times :", con.execute("SELECT count(*) FROM stop_times").fetchone()[0],
      "| StopAreas :", con.execute("SELECT count(*) FROM stops WHERE location_type='1'").fetchone()[0])
print("calendar.txt absent → le service est défini uniquement par calendar_dates")

# Trajets directs (sans correspondance) sur un jour type, trains uniquement.
con.execute(f"""
CREATE TABLE st AS
SELECT t.trip_id,
       right(s.parent_station, 8)                           AS uic,
       cast(st.stop_sequence AS int)                        AS seq,
       cast(split_part(st.arrival_time, ':', 1) AS int) * 60 + cast(split_part(st.arrival_time, ':', 2) AS int)     AS arr,
       cast(split_part(st.departure_time, ':', 1) AS int) * 60 + cast(split_part(st.departure_time, ':', 2) AS int) AS dep
FROM stop_times st
JOIN trips t USING (trip_id)
JOIN routes r USING (route_id)
JOIN calendar_dates cd ON cd.service_id = t.service_id AND cd.date = '{JOUR_TYPE}' AND cd.exception_type = '1'
JOIN stops s ON s.stop_id = st.stop_id
WHERE r.route_type = '2'
""")
print(f"Trains circulant le {JOUR_TYPE} :", con.execute("SELECT count(DISTINCT trip_id) FROM st").fetchone()[0])
con.execute("""
CREATE TABLE liaisons AS
SELECT o.uic AS uic_o, d.uic AS uic_d,
       min(d.arr - o.dep) AS duree_min,
       count(DISTINCT o.trip_id) AS trains_jour
FROM st o JOIN st d ON o.trip_id = d.trip_id AND d.seq > o.seq AND o.uic <> d.uic
GROUP BY ALL
""")
print("Paires gare→gare directes :", con.execute("SELECT count(*) FROM liaisons").fetchone()[0])

uic_gtfs = set(r[0] for r in con.execute("SELECT DISTINCT uic FROM st").fetchall())
uic_gares = set(gares["codes_uic"].dropna())
print(f"Jointure GTFS ↔ référentiel gares : {len(uic_gtfs & uic_gares)}/{len(uic_gtfs)} UIC du GTFS retrouvés")

noms = dict(zip(gares["codes_uic"], gares["nom"]))
for uic, nom in ORIGINES_TEST.items():
    df = con.execute(f"SELECT uic_d, duree_min, trains_jour FROM liaisons WHERE uic_o = '{uic}'").df()
    df["nom"] = df["uic_d"].map(noms)
    print(f"\nDepuis {nom} ({uic}) : {len(df)} gares en direct ;",
          {f"<{h}h": int((df.duree_min <= h * 60).sum()) for h in (1, 2, 3, 4)})
    print(df.sort_values("duree_min").iloc[::max(1, len(df) // 8)].head(10).to_string(index=False))

# ---------------------------------------------------------------- DATAtourisme
titre("3. DATAtourisme (Auvergne-Rhône-Alpes)")
poi = pd.read_csv(RAW / "datatourisme-ara.csv", dtype=str)
print(f"{len(poi)} POI — colonnes : {list(poi.columns)}")
poi["Latitude"] = pd.to_numeric(poi["Latitude"], errors="coerce")
poi["Longitude"] = pd.to_numeric(poi["Longitude"], errors="coerce")
print("Coordonnées manquantes :", poi[["Latitude", "Longitude"]].isna().any(axis=1).sum(),
      "| doublons URI :", poi["URI_ID_du_POI"].duplicated().sum())
types = (poi["Categories_de_POI"].str.split("|").explode()
         .loc[lambda s: s.str.contains("datatourisme.fr/ontology/core#", na=False)]
         .str.split("#").str[-1])
generiques = {"PlaceOfInterest", "PointOfInterest"}
print("Types les plus fréquents :", types[~types.isin(generiques)].value_counts().head(25).to_dict())
print("Description vide :", poi["Description"].isna().mean().round(3),
      "| Périodes d'ouverture vides :", poi["Periodes_regroupees"].isna().mean().round(3))
print("Encodage : 'étoiles' mal décodé dans Classements_du_POI :",
      poi["Classements_du_POI"].str.contains("�", na=False).sum(), "lignes")

p = poi.dropna(subset=["Latitude", "Longitude"])
g_poi = gpd.GeoDataFrame(p, geometry=gpd.points_from_xy(p.Longitude, p.Latitude), crs=4326).to_crs(L93)
proche = gpd.sjoin_nearest(g_poi, g_ara[["nom", "segment_drg", "geometry"]], distance_col="dist_m")
for seuil in (1000, 2000, 5000):
    print(f"POI à moins de {seuil / 1000:g} km d'une gare : {(proche.dist_m <= seuil).mean():.1%}")
par_gare = proche[proche.dist_m <= 2000].groupby("nom").size()
print(f"Gares ARA avec ≥1 POI à 2 km : {len(par_gare)}/{len(g_ara)} ; médiane {par_gare.median():.0f} POI")
print("Top 10 :", par_gare.sort_values(ascending=False).head(10).to_dict())

# Section « Aménagements cyclables » retirée le 8/12 : le vélo est sorti du périmètre.

# ---------------------------------------------------------------- Régularité
titre("5. Régularité")
for f, cle in [("regularite-mensuelle-ter.csv", "region"),
               ("regularite-mensuelle-tgv-aqst.csv", "gare_depart"),
               ("regularite-mensuelle-intercites.csv", "depart")]:
    r = pd.read_csv(RAW / f, sep=";", encoding="utf-8-sig", dtype=str)
    print(f"{f}: {len(r)} lignes, {r.date.min()} → {r.date.max()}, {r[cle].nunique()} valeurs de « {cle} »")
ter = pd.read_csv(RAW / "regularite-mensuelle-ter.csv", sep=";", encoding="utf-8-sig")
print("Régions TER :", sorted(ter.region.unique()))
tgv = pd.read_csv(RAW / "regularite-mensuelle-tgv-aqst.csv", sep=";", encoding="utf-8-sig")
ara_gares_tgv = sorted({g for g in pd.concat([tgv.gare_depart, tgv.gare_arrivee]).unique()
                        if any(k in g for k in ("LYON", "GRENOBLE", "CHAMBERY", "ANNECY", "ST ETIENNE", "VALENCE"))})
print("Gares TGV ARA dans le jeu AQST :", ara_gares_tgv)
