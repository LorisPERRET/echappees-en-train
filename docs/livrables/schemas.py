"""Génère les deux schémas du livrable 2 (pipeline et modèle de données) en SVG.

Usage : python docs/livrables/schemas.py
"""

from pathlib import Path
from xml.sax.saxutils import escape

ICI = Path(__file__).resolve().parent
BLEU, ENCRE, GRIS, FILET, FOND, RAIL = "#000091", "#161616", "#5a5a5a", "#c8c8c8", "#f6f6f6", "#f2b705"
POLICE = "Inter, Helvetica Neue, Arial, sans-serif"


def txt(x, y, s, taille=11, poids=400, couleur=ENCRE, ancre="start", mono=False):
    famille = "JetBrains Mono, Menlo, monospace" if mono else POLICE
    return (f'<text x="{x}" y="{y}" font-family="{famille}" font-size="{taille}" font-weight="{poids}" '
            f'fill="{couleur}" text-anchor="{ancre}">{escape(s)}</text>')


def boite(x, y, l, h, titre, lignes=(), fond="white", bord=FILET, titre_couleur=ENCRE, mono=False):
    out = [f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="3" fill="{fond}" stroke="{bord}"/>',
           txt(x + 8, y + 16, titre, 11, 600, titre_couleur)]
    for i, s in enumerate(lignes):
        out.append(txt(x + 8, y + 32 + 13 * i, s, 9, 400, GRIS, mono=mono))
    return "\n".join(out)


def fleche(x1, y1, x2, y2, couleur=GRIS):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{couleur}" stroke-width="1.3" '
            f'marker-end="url(#pointe)"/>')


def svg(l, h, corps):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {l} {h}" width="{l}" height="{h}">'
            '<defs><marker id="pointe" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{GRIS}"/></marker></defs>'
            f'{corps}</svg>')


# --------------------------------------------------------------------------- pipeline
def pipeline() -> str:
    p = []
    # sources
    p.append(txt(10, 14, "Sources ouvertes", 10, 600, BLEU))
    sources = [("Horaires SNCF (GTFS)", "SNCF Open Data · ODbL"),
               ("Gares de voyageurs", "data.sncf.com · ODbL"),
               ("Fréquentation des gares", "data.sncf.com · ODbL"),
               ("Régularité TER / TGV / IC", "data.sncf.com · ODbL"),
               ("DATAtourisme, région ARA", "data.gouv.fr · Licence Ouverte")]
    for i, (t, s) in enumerate(sources):
        y = 22 + i * 46
        p.append(boite(10, y, 170, 38, t, [s], fond=FOND))
        p.append(fleche(180, y + 19, 214, 130))
    # étapes
    etapes = [
        (218, "download.py", ["télécharge, horodate", "manifest.json", "(URL, licence, taille)"]),
        (368, "build.py", ["nettoie, normalise", "jointures spatiales", "(GeoPandas, L93)"]),
        (518, "checks.py", ["contrôles qualité", "scénario de recette", "échec = pas de mise en ligne"]),
    ]
    for x, t, l in etapes:
        p.append(boite(x, 92, 128, 76, t, l, bord=BLEU, titre_couleur=BLEU))
    p.append(fleche(346, 130, 366, 130))
    p.append(fleche(496, 130, 516, 130))
    p.append(boite(218, 196, 128, 40, "data/raw/", ["≈ 53 Mo, non versionné"], fond=FOND))
    p.append(boite(368, 196, 128, 40, "escapades.duckdb", ["9 tables · 22 Mo"], fond="#fffbea", bord=RAIL))
    p.append(fleche(282, 168, 282, 194))
    p.append(fleche(432, 168, 432, 194))
    # sorties
    p.append(fleche(646, 118, 676, 70))
    p.append(fleche(646, 142, 676, 196))
    p.append(boite(680, 36, 150, 64, "Application", ["requetes.py (SQL)", "app.py (Streamlit)", "lecture seule"],
                   bord=BLEU, titre_couleur=BLEU))
    p.append(boite(680, 166, 150, 64, "Analyses (livrable 3)", ["features.py", "typologie, pépites,", "régularité"],
                   bord=BLEU, titre_couleur=BLEU))
    # automatisation
    p.append(f'<rect x="210" y="258" width="620" height="22" rx="3" fill="none" stroke="{GRIS}" stroke-dasharray="4 3"/>')
    p.append(txt(520, 273, "GitHub Actions, chaque lundi : download → build → checks → publication de la base "
                 "(release « donnees »)", 9, 400, GRIS, "middle"))
    return svg(840, 290, "\n".join(p))


# --------------------------------------------------------------------------- modèle de données
TABLES = {
    "circulations": (10, 10, ["service_id", "date"]),
    "regularite_ter": (10, 80, ["date (mois), region", "trains programmés,", "circulés, annulés, en retard"]),
    "sources": (10, 160, ["source, url, producer", "licence, size_bytes", "downloaded_at"]),
    "dessertes": (220, 10, ["trip_id", "service_id → circulations", "uic_o → gares", "uic_d → gares", "mode, ligne",
                            "dep_min, arr_min", "duree_min, distance_km"]),
    "regularite_od": (220, 150, ["date, mode", "gare_depart, gare_arrivee", "trains_prevus, annulés,",
                                 "retard, taux_regularite"]),
    "gares": (430, 10, ["uic (clé)", "nom, lat, lon", "dept, in_aura", "segment (A/B/C)", "voyageurs_2025"]),
    "lieux_gares": (430, 130, ["uic → gares", "id_lieu → lieux", "distance_m (≤ 5 000)"]),
    "lieux": (640, 10, ["id_lieu (clé)", "nom, theme, type_libelle", "types, lat, lon", "adresse, commune",
                        "description, periodes", "site_web, classement", "createur, date_maj, uri"]),
    "evenements": (640, 150, ["id_lieu → lieux", "debut, fin"]),
}
LARGEUR = 190


def hauteur(n):
    return 24 + 13 * n


def schema() -> str:
    p = []
    for nom, (x, y, cols) in TABLES.items():
        central = nom in ("dessertes", "gares", "lieux", "lieux_gares")
        p.append(f'<rect x="{x}" y="{y}" width="{LARGEUR}" height="{hauteur(len(cols))}" rx="3" fill="white" '
                 f'stroke="{BLEU if central else FILET}"/>')
        p.append(f'<rect x="{x}" y="{y}" width="{LARGEUR}" height="20" rx="3" fill="{BLEU if central else FOND}"/>')
        p.append(txt(x + 8, y + 14, nom, 10.5, 600, "white" if central else ENCRE, mono=True))
        for i, c in enumerate(cols):
            p.append(txt(x + 8, y + 33 + 13 * i, c, 8.6, 400, GRIS, mono=True))
    lien = lambda x1, y1, x2, y2: f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{BLEU}" stroke-width="1.1" fill="none"/>'
    p.append(lien(200, 35, 220, 47))          # circulations ↔ dessertes (service_id)
    p.append(lien(410, 60, 430, 40))          # dessertes ↔ gares
    p.append(lien(525, 99, 525, 130))         # gares ↔ lieux_gares
    p.append(lien(620, 160, 640, 60))         # lieux_gares ↔ lieux
    p.append(lien(735, 125, 735, 150))        # lieux ↔ evenements
    return svg(840, 240, "\n".join(p))


# --------------------------------------------------------------------------- déploiement
def deploiement() -> str:
    p = []
    p.append(boite(10, 20, 150, 64, "Sources ouvertes", ["SNCF, DATAtourisme", "Train Nomade", "Wikimedia Commons"], fond=FOND))
    p.append(boite(200, 10, 190, 84, "GitHub Actions", ["chaque lundi, 4 h UTC", "données → base → contrôles", "→ analyses → retards → photos", "contrôle en échec = rien de publié"],
                   bord=BLEU, titre_couleur=BLEU))
    p.append(boite(200, 130, 190, 64, "Dépôt GitHub (public)", ["code, scripts, analyses", "release « donnees » :", "escapades.duckdb (ODbL)"],
                   fond="#fffbea", bord=RAIL))
    p.append(boite(430, 130, 190, 64, "Streamlit Community Cloud", ["app/app.py", "télécharge la base (≤ 1 j)", "cache 24 h"],
                   bord=BLEU, titre_couleur=BLEU))
    p.append(boite(430, 10, 190, 64, "data.gouv.fr", ["fiche de réutilisation", "liée aux 6 jeux de données"], fond=FOND))
    p.append(boite(660, 130, 120, 64, "Léa", ["navigateur", "ordinateur ou", "téléphone"], fond=FOND))
    p.append(boite(10, 130, 150, 64, "GitLab ISIMA", ["dépôt de travail (privé)", "copié vers GitHub"], fond=FOND))
    p.append(fleche(160, 162, 198, 162))
    p.append(fleche(160, 52, 198, 52))
    p.append(fleche(295, 94, 295, 128))
    p.append(fleche(390, 162, 428, 162))
    p.append(fleche(620, 162, 658, 162))
    p.append(fleche(525, 74, 525, 128))
    p.append(txt(533, 106, "lien vers l'application", 8.5, 400, GRIS))
    return svg(790, 204, "\n".join(p))


if __name__ == "__main__":
    (ICI / "pipeline.svg").write_text(pipeline())
    (ICI / "schema.svg").write_text(schema())
    (ICI / "deploiement.svg").write_text(deploiement())
    print("ok")
