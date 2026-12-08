"""Contrôles de qualité de la base et scénarios d'acceptation (Miro, phase 5).

Usage : python etl/checks.py      → code de sortie 1 si un contrôle échoue.
"""

from __future__ import annotations

import math
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import requetes as rq  # noqa: E402

# Gares pilotes proposées pour la V1 (Miro : « 3 gares AURA à sélectionner »).
PILOTES = {"87723197": "Lyon Part-Dieu", "87734004": "Clermont-Ferrand", "87747006": "Grenoble"}
JOUR_TEST = date(2026, 12, 19)  # un samedi (histoire de Léa)

echecs: list[str] = []


def controle(nom: str, ok: bool, detail: str = "") -> None:
    print(f"  {'OK ' if ok else 'KO '} {nom}{' — ' + detail if detail else ''}")
    if not ok:
        echecs.append(nom)


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 2 * 6_371_000 * math.asin(math.sqrt(a))


def main() -> int:
    con = rq.connexion()
    q = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731

    print("Intégrité")
    controle("UIC unique dans gares", q("SELECT count(*) - count(DISTINCT uic) FROM gares") == 0)
    controle("toutes les dessertes relient deux gares AURA",
             q("""SELECT count(*) FROM dessertes d LEFT JOIN gares a ON a.uic = d.uic_o AND a.in_aura
                  LEFT JOIN gares b ON b.uic = d.uic_d AND b.in_aura WHERE a.uic IS NULL OR b.uic IS NULL""") == 0)
    n_bad = q("SELECT count(*) FROM dessertes WHERE duree_min <= 0 OR duree_min > 720")
    controle("durées de trajet dans ]0 ; 12 h]", n_bad == 0, f"{n_bad} anomalies")
    controle("chaque service de dessertes a des jours de circulation",
             q("""SELECT count(DISTINCT d.service_id) FROM dessertes d
                  WHERE NOT EXISTS (SELECT 1 FROM circulations c WHERE c.service_id = d.service_id)""") == 0)
    controle("lieux dédoublonnés (id unique)", q("SELECT count(*) - count(DISTINCT id_lieu) FROM lieux") == 0)
    controle("lieux dans l'emprise AURA",
             q("SELECT count(*) FROM lieux WHERE lat NOT BETWEEN 44 AND 46.9 OR lon NOT BETWEEN 2 AND 7.3") < 50)

    print("Classement des lieux")
    for t, libelle in [("BistroOrWineBar", "bars"), ("Library", "bibliothèques"), ("Restaurant", "restaurants"),
                       ("Stadium", "stades")]:
        n = q(f"SELECT count(*) FROM lieux WHERE list_contains(types, '{t}') "
              f"AND list_contains({list(rq.THEMES_VISITE)}, theme) AND theme <> 'Événements' "
              f"AND NOT regexp_matches(lower(nom), '{rq.NOMS_SAUVEGARDE}') "
              f"AND NOT list_has_any(types, {sorted(rq.TYPES_SAUVEGARDE)})")
        controle(f"aucun lieu de type {libelle} compté comme visite", n == 0, f"{n} trouvés")
    n = q("SELECT count(*) FROM lieux l WHERE theme = 'Événements' "
          "AND NOT EXISTS (SELECT 1 FROM evenements e WHERE e.id_lieu = l.id_lieu)")
    controle("chaque événement a au moins une date", n == 0, f"{n} sans date")
    n = q("SELECT count(*) FROM evenements WHERE fin < debut")
    controle("périodes d'événements cohérentes (fin ≥ début)", n == 0, f"{n} inversées")

    print("Distances gare → lieu (10 couples tirés au hasard, recalculées)")
    pairs = con.execute("""
        SELECT g.nom, l.nom, lg.distance_m, g.lat, g.lon, l.lat, l.lon
        FROM (SELECT * FROM lieux_gares USING SAMPLE reservoir(10 ROWS) REPEATABLE (42)) lg
        JOIN gares g USING (uic) JOIN lieux l USING (id_lieu)
    """).fetchall()
    for gare, lieu, d, glat, glon, llat, llon in pairs:
        ref = haversine_m(glat, glon, llat, llon)
        controle(f"{gare} → {lieu[:40]}", abs(ref - d) < max(30, 0.01 * ref), f"{d} m (réf. {ref:.0f} m)")

    print(f"Scénario d'acceptation : gare pilote + date desservie ({JOUR_TEST:%A %d/%m/%Y}), départ dès 7 h")
    for uic, nom in PILOTES.items():
        df = rq.destinations(con, uic, JOUR_TEST, heure_min=7 * 60)
        complet = df[["duree_min", "trains_jour", "visites_5km"]].notna().all().all()
        controle(f"{nom} : destinations avec durée, nombre de trains et visites", len(df) > 0 and complet,
                 f"{len(df)} destinations, {int((df.visites_5km > 0).sum())} avec visites, "
                 f"{int(df.evenements_jour.sum())} événements ce jour ; plus proche : "
                 + (f"{df.iloc[0].nom} en {df.iloc[0].duree_min} min" if len(df) else "—"))

    print("Cas limites")
    hors = rq.destinations(con, "87723197", date(2027, 7, 14))
    controle("date hors période GTFS → aucun résultat (et pas d'erreur)", hors.empty)
    tard = rq.destinations(con, "87723197", JOUR_TEST, heure_min=23 * 60 + 59)
    controle("départ à 23 h 59 → peu ou pas de résultats", len(tard) < 10, f"{len(tard)} destinations")
    controle("gare hors AURA (Paris Gare de Lyon) → aucun résultat",
             rq.destinations(con, "87686006", JOUR_TEST).empty)

    print(f"\n{'Tous les contrôles passent' if not echecs else f'{len(echecs)} contrôle(s) en échec'}")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
