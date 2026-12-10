"""Construit la base data/processed/escapades.duckdb à partir de data/raw/ (Phase 1).

Usage : python etl/build.py

Tables produites
    sources        provenance, licence et date de chaque fichier (fraîcheur visible dans l'app)
    gares          une ligne par code UIC ; in_aura ; fréquentation 2025
    dessertes      chaque couple (gare A → gare B) desservi par un même train, A et B en AURA
    circulations   jours de circulation de chaque service_id du GTFS
    lieux          lieux DATAtourisme dédoublonnés, avec thème et libellé de type
    lieux_gares    rattachement lieu ↔ gare AURA à moins de RAYON_LIEUX_M (vol d'oiseau)
    evenements     dates des événements (un lieu « Événements » n'est visible que ces jours-là) ; `jours` :
                   jours de la semaine d'un événement récurrent (NULL = tous, [] = jour inconnu)
    regularite_ter régularité mensuelle TER en AURA
    regularite_od  régularité mensuelle TGV / Intercités par liaison (noms de gares SNCF)
"""

from __future__ import annotations

import json
import re
import sys
import time
import zipfile

import duckdb
import geopandas as gpd
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from config import (ARA_DEPTS, DB_PATH, L93, LIBELLES_TYPES, MODES_TRAIN, PROCESSED, RAW,  # noqa: E402
                    NOMS_SAUVEGARDE, RAYON_LIEUX_M, REGIONS_TER_ARA, THEME_DEFAUT, THEMES,
                    TYPES_EQUIPEMENT, TYPES_SAUVEGARDE)
from nettoyage import DUREE_RECURRENT_J, ReparateurAccents, jours_semaine  # noqa: E402


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def read_sncf(name: str) -> pd.DataFrame:
    return pd.read_csv(RAW / name, sep=";", dtype=str, encoding="utf-8-sig")


# --------------------------------------------------------------------------- sources
def build_sources(con: duckdb.DuckDBPyConnection) -> None:
    manifest = json.loads((RAW / "manifest.json").read_text())
    df = pd.DataFrame([{"source": k, **v} for k, v in manifest.items()])
    con.execute("CREATE TABLE sources AS SELECT * FROM df")


# --------------------------------------------------------------------------- gares
def build_gares(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    g = read_sncf("gares-de-voyageurs.csv")
    lat_lon = g["position_geographique"].str.split(",", expand=True).astype(float)
    g["lat"], g["lon"] = lat_lon[0], lat_lon[1]
    # Quelques gares portent plusieurs codes UIC (« 87318964;87981902 ») : une ligne par code.
    g["uic"] = g["codes_uic"].str.split(";")
    g["segment"] = g["segment_drg"].str.split(";").str[0]
    g = g.explode("uic")
    g["dept"] = g["codeinsee"].str[:2]
    g["in_aura"] = g["dept"].isin(ARA_DEPTS)

    freq = read_sncf("frequentation-gares.csv")[["code_uic_complet", "total_voyageurs_2025"]]
    freq.columns = ["uic", "voyageurs_2025"]
    freq["voyageurs_2025"] = pd.to_numeric(freq["voyageurs_2025"], errors="coerce")
    g = g.merge(freq.drop_duplicates("uic"), on="uic", how="left")

    g = g[["uic", "nom", "libellecourt", "segment", "lat", "lon", "codeinsee", "dept", "in_aura",
           "voyageurs_2025", "id"]].rename(columns={"id": "id_gare"}).drop_duplicates("uic")
    con.execute("CREATE TABLE gares AS SELECT * FROM g")
    log(f"gares : {len(g)} codes UIC, dont {g.in_aura.sum()} en AURA")
    return g


# --------------------------------------------------------------------------- GTFS
def build_dessertes(con: duckdb.DuckDBPyConnection) -> None:
    tmp = PROCESSED / "_gtfs"
    tmp.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RAW / "sncf-gtfs.zip") as z:
        for f in ("routes.txt", "trips.txt", "stop_times.txt", "stops.txt", "calendar_dates.txt", "feed_info.txt"):
            z.extract(f, tmp)
            con.execute(f"CREATE TEMP VIEW gtfs_{f[:-4]} AS "
                        f"SELECT * FROM read_csv('{tmp / f}', all_varchar=true, header=true)")

    # Le flux SNCF n'a pas de calendar.txt : les jours de circulation sont tous dans calendar_dates
    # (exception_type = 1 uniquement, vérifié en phase 0).
    con.execute("""
        CREATE TABLE circulations AS
        SELECT DISTINCT service_id, strptime(date, '%Y%m%d')::DATE AS date
        FROM gtfs_calendar_dates WHERE exception_type = '1'
    """)

    modes = ", ".join(f"'{m}'" for m in MODES_TRAIN)
    con.execute(f"""
        CREATE TEMP TABLE arrets AS
        SELECT st.trip_id,
               t.service_id,
               r.route_short_name                                         AS ligne,
               regexp_extract(st.stop_id, 'StopPoint:OCE(.*)-[0-9A-Z]+$', 1) AS mode,
               right(s.parent_station, 8)                                 AS uic,
               cast(st.stop_sequence AS INT)                              AS seq,
               60 * cast(split_part(st.arrival_time, ':', 1) AS INT)
                  + cast(split_part(st.arrival_time, ':', 2) AS INT)      AS arr_min,
               60 * cast(split_part(st.departure_time, ':', 1) AS INT)
                  + cast(split_part(st.departure_time, ':', 2) AS INT)    AS dep_min,
               st.pickup_type, st.drop_off_type
        FROM gtfs_stop_times st
        JOIN gtfs_trips  t USING (trip_id)
        JOIN gtfs_routes r USING (route_id)
        JOIN gtfs_stops  s ON s.stop_id = st.stop_id
        JOIN gares       g ON g.uic = right(s.parent_station, 8) AND g.in_aura
        WHERE mode IN ({modes})
    """)
    # Montée possible en o (pickup_type <> 1), descente possible en d (drop_off_type <> 1).
    con.execute("""
        CREATE TABLE dessertes AS
        SELECT o.trip_id, o.service_id, o.mode, o.ligne,
               o.uic AS uic_o, d.uic AS uic_d,
               o.dep_min, d.arr_min, d.arr_min - o.dep_min AS duree_min,
               round(2 * 6371 * asin(sqrt(
                   pow(sin(radians(gd.lat - go.lat) / 2), 2)
                   + cos(radians(go.lat)) * cos(radians(gd.lat)) * pow(sin(radians(gd.lon - go.lon) / 2), 2)
               )), 1) AS distance_km
        FROM arrets o
        JOIN arrets d ON d.trip_id = o.trip_id AND d.seq > o.seq AND d.uic <> o.uic
        JOIN gares go ON go.uic = o.uic
        JOIN gares gd ON gd.uic = d.uic
        WHERE coalesce(o.pickup_type, '0') <> '1' AND coalesce(d.drop_off_type, '0') <> '1'
    """)
    n, trips = con.execute("SELECT count(*), count(DISTINCT trip_id) FROM dessertes").fetchone()
    log(f"dessertes : {n} couples gare→gare sur {trips} trains ; "
        f"circulations : {con.execute('SELECT min(date), max(date) FROM circulations').fetchone()}")


# --------------------------------------------------------------------------- lieux
def _theme(types: set[str], nom: str = "") -> str:
    if (types & TYPES_EQUIPEMENT and not types & TYPES_SAUVEGARDE
            and not re.search(NOMS_SAUVEGARDE, nom or "", re.IGNORECASE)
            and "EntertainmentAndEvent" not in types):
        return THEME_DEFAUT
    for theme, cibles in THEMES:
        if types & cibles:
            return theme
    return THEME_DEFAUT


def _libelle(types: set[str], theme: str) -> str:
    for t, libelle in LIBELLES_TYPES.items():
        if t in types:
            return libelle
    return theme


def _periodes(txt: str | float) -> list[tuple[str, str]]:
    """« 2026-12-12<->2026-12-13|2026-12-19<->2026-12-19 » → [(début, fin), …]."""
    if not isinstance(txt, str):
        return []
    return [tuple(p.split("<->", 1)) for p in txt.split("|") if "<->" in p]


def _site_web(contacts: str | float) -> str | None:
    if not isinstance(contacts, str):
        return None
    urls = [c for c in contacts.split("#") if c.startswith("http")]
    return urls[0] if urls else None


def _classement(txt: str | float) -> str | None:
    # La source contient des caractères perdus (« 2 ��toiles ») : on reconstruit « 2 étoiles ».
    if not isinstance(txt, str):
        return None
    txt = re.sub(r"(\d)\s*�+toiles", r"\1 étoiles", txt)
    return txt.replace("#", " — ").strip(" —") or None


def build_lieux(con: duckdb.DuckDBPyConnection, gares: pd.DataFrame) -> None:
    p = pd.read_csv(RAW / "datatourisme-ara.csv", dtype=str)
    n_brut = len(p)
    p["lat"] = pd.to_numeric(p.Latitude, errors="coerce")
    p["lon"] = pd.to_numeric(p.Longitude, errors="coerce")
    p = p.dropna(subset=["lat", "lon"])
    # Dédoublonnage 1 : même identifiant DATAtourisme → version la plus récente.
    p = p.sort_values("Date_de_mise_a_jour", ascending=False).drop_duplicates("URI_ID_du_POI")
    # Dédoublonnage 2 : même nom au même endroit (≈ 10 m), publié par deux offices.
    p["_cle"] = p.Nom_du_POI.str.lower().str.strip() + p.lat.round(4).astype(str) + p.lon.round(4).astype(str)
    p = p.drop_duplicates("_cle")

    types = p.Categories_de_POI.fillna("").str.findall(r"datatourisme\.fr/ontology/core#(\w+)")
    p["types"] = types.map(lambda t: sorted(set(t) - {"PointOfInterest", "PlaceOfInterest"}))
    p["theme"] = [_theme(set(t), nom) for t, nom in zip(types, p.Nom_du_POI)]
    p["type_libelle"] = [_libelle(set(t), th) for t, th in zip(types, p["theme"])]
    cp_commune = p.Code_postal_et_commune.fillna("").str.split("#", n=1)
    p["code_postal"] = cp_commune.str[0].replace("", None)
    accents = ReparateurAccents(pd.concat([p.Nom_du_POI, p.Adresse_postale, p.Description]).dropna())
    p["commune"] = cp_commune.str[1].map(accents.texte)
    p["site_web"] = p.Contacts_du_POI.map(_site_web)
    p["classement"] = p.Classements_du_POI.map(_classement)
    p["id_lieu"] = p.URI_ID_du_POI.str.rsplit("/", n=1).str[-1]

    # Dates des événements : on écarte ceux entièrement passés avant le début des horaires SNCF.
    debut_gtfs = str(con.execute("SELECT min(date) FROM circulations").fetchone()[0])
    ev = [(i, d, f) for i, th, per in zip(p.id_lieu, p.theme, p.Periodes_regroupees)
          if th == "Événements" for d, f in _periodes(per)]
    ev = pd.DataFrame(ev, columns=["id_lieu", "debut", "fin"])
    ev["debut"] = pd.to_datetime(ev.debut, errors="coerce").dt.date
    ev["fin"] = pd.to_datetime(ev.fin, errors="coerce").dt.date
    ev = ev.dropna()
    ev = ev[ev.fin >= pd.Timestamp(debut_gtfs).date()]
    p = p[(p.theme != "Événements") | p.id_lieu.isin(ev.id_lieu)]
    # Événements récurrents (marchés surtout) publiés comme une seule période de plusieurs mois : on lit
    # leurs jours dans le texte. Un marché sans jour indiqué n'est jamais affiché comme « ce jour-là ».
    textes = dict(zip(p.id_lieu, p.Nom_du_POI.fillna("") + " " + p.Description.fillna("")))
    marche = dict(zip(p.id_lieu, p.type_libelle == "Marché"))
    long = (pd.to_datetime(ev.fin) - pd.to_datetime(ev.debut)).dt.days > DUREE_RECURRENT_J
    ev["jours"] = [(jours_semaine(textes[i]) or ([] if marche[i] else None)) if l else None
                   for i, l in zip(ev.id_lieu, long)]
    n_lus, n_inconnus = (sum(1 for j in ev.jours if isinstance(j, list) and bool(j) == v) for v in (True, False))
    log(f"événements récurrents : {n_lus} avec jours lus dans le texte, {n_inconnus} marchés sans jour indiqué")
    ev["cle_jours"] = ev.jours.map(lambda j: None if j is None else ",".join(map(str, j)))
    ev = ev.drop_duplicates(["id_lieu", "debut", "fin"])
    con.execute("""CREATE TABLE evenements AS SELECT id_lieu, debut, fin,
                   CASE WHEN cle_jours IS NULL THEN NULL WHEN cle_jours = '' THEN []::INTEGER[]
                        ELSE string_split(cle_jours, ',')::INTEGER[] END AS jours FROM ev""")

    lieux = p.rename(columns={
        "Nom_du_POI": "nom", "Adresse_postale": "adresse", "Description": "description",
        "Periodes_regroupees": "periodes", "Createur_de_la_donnee": "createur",
        "Date_de_mise_a_jour": "date_maj", "URI_ID_du_POI": "uri",
    })[["id_lieu", "nom", "theme", "type_libelle", "types", "lat", "lon", "adresse", "code_postal", "commune",
        "description", "periodes", "classement", "site_web", "createur", "date_maj", "uri"]]
    con.execute("CREATE TABLE lieux AS SELECT * FROM lieux")

    # Rattachement lieu ↔ gare AURA, distance à vol d'oiseau (≠ durée de marche, cf. Miro).
    ga = gares[gares.in_aura]
    g_gares = gpd.GeoDataFrame(ga[["uic"]], geometry=gpd.points_from_xy(ga.lon, ga.lat), crs=4326).to_crs(L93)
    g_lieux = gpd.GeoDataFrame(lieux[["id_lieu"]], geometry=gpd.points_from_xy(lieux.lon, lieux.lat),
                               crs=4326).to_crs(L93)
    zones = g_gares.copy()
    zones["geometry"] = zones.buffer(RAYON_LIEUX_M)
    lg = gpd.sjoin(g_lieux, zones, predicate="within")[["id_lieu", "uic"]]
    lg = lg.merge(g_gares.rename(columns={"geometry": "g_gare"}), on="uic")
    lg["distance_m"] = gpd.GeoSeries(g_lieux.set_index("id_lieu").loc[lg.id_lieu].geometry.values, crs=L93) \
        .distance(gpd.GeoSeries(lg.g_gare.values, crs=L93)).round().astype(int).values
    lg = lg[["uic", "id_lieu", "distance_m"]]
    con.execute("CREATE TABLE lieux_gares AS SELECT * FROM lg")
    log(f"lieux : {n_brut} → {len(lieux)} après dédoublonnage ; "
        f"{lg.id_lieu.nunique()} rattachés à au moins une gare (≤ {RAYON_LIEUX_M / 1000:g} km), "
        f"{len(lg)} couples lieu-gare ; {ev.id_lieu.nunique()} événements à venir")
    log("thèmes : " + str(lieux.theme.value_counts().to_dict()))


# --------------------------------------------------------------------------- régularité
def build_regularite(con: duckdb.DuckDBPyConnection) -> None:
    ter = read_sncf("regularite-mensuelle-ter.csv")
    ter = ter[ter.region.isin(REGIONS_TER_ARA)].copy()
    for c in ("nombre_de_trains_programmes", "nombre_de_trains_ayant_circule",
              "nombre_de_trains_annules", "nombre_de_trains_en_retard_a_l_arrivee", "taux_de_regularite"):
        ter[c] = pd.to_numeric(ter[c], errors="coerce")
    ter = ter.drop(columns=["commentaires",
                            "nombre_de_trains_a_l_heure_pour_un_train_en_retard_a_l_arrivee"], errors="ignore")
    con.execute("CREATE TABLE regularite_ter AS SELECT * FROM ter ORDER BY date")

    tgv = read_sncf("regularite-mensuelle-tgv-aqst.csv")
    tgv = pd.DataFrame({
        "date": tgv.date, "mode": "TGV", "gare_depart": tgv.gare_depart, "gare_arrivee": tgv.gare_arrivee,
        "trains_prevus": pd.to_numeric(tgv.nb_train_prevu, errors="coerce"),
        "trains_annules": pd.to_numeric(tgv.nb_annulation, errors="coerce"),
        "trains_retard_arrivee": pd.to_numeric(tgv.nb_train_retard_arrivee, errors="coerce"),
        "retard_moyen_arrivee_min": pd.to_numeric(tgv.retard_moyen_arrivee, errors="coerce"),
    })
    ic = read_sncf("regularite-mensuelle-intercites.csv")
    ic = pd.DataFrame({
        "date": ic.date, "mode": "INTERCITES", "gare_depart": ic.depart, "gare_arrivee": ic.arrivee,
        "trains_prevus": pd.to_numeric(ic.nombre_de_trains_programmes, errors="coerce"),
        "trains_annules": pd.to_numeric(ic.nombre_de_trains_annules, errors="coerce"),
        "trains_retard_arrivee": pd.to_numeric(ic.nombre_de_trains_en_retard_a_l_arrivee, errors="coerce"),
        "retard_moyen_arrivee_min": None,
    })
    od = pd.concat([tgv, ic], ignore_index=True)
    od["taux_regularite"] = (100 * (1 - od.trains_retard_arrivee / (od.trains_prevus - od.trains_annules))).round(1)
    con.execute("CREATE TABLE regularite_od AS SELECT * FROM od ORDER BY date")
    dernier = con.execute("""SELECT date, taux_de_regularite FROM regularite_ter
                             WHERE region = 'Auvergne-Rhône-Alpes' ORDER BY date DESC LIMIT 1""").fetchone()
    log(f"régularité : TER AURA {len(ter)} mois (dernier {dernier}) ; {len(od)} lignes TGV/Intercités")


def main() -> int:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    tmp_db = DB_PATH.with_suffix(".building.duckdb")
    tmp_db.unlink(missing_ok=True)
    con = duckdb.connect(str(tmp_db))
    t0 = time.time()
    build_sources(con)
    gares = build_gares(con)
    build_dessertes(con)
    build_lieux(con, gares)
    build_regularite(con)
    con.execute("CREATE INDEX idx_dessertes_o ON dessertes (uic_o)")
    con.execute("CREATE INDEX idx_lieux_gares ON lieux_gares (uic)")
    con.close()
    tmp_db.replace(DB_PATH)  # remplacement atomique : l'app ne lit jamais une base à moitié construite
    log(f"OK — {DB_PATH.relative_to(DB_PATH.parents[2])} ({DB_PATH.stat().st_size / 1e6:.0f} Mo) en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
