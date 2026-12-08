"""Ajoute à la base une photo par commune de gare AURA, avec son auteur et sa licence.

Usage : python etl/photos.py   (après etl/build.py)

Source : Wikidata (propriété « image », P18, de la commune retrouvée par son code INSEE, P374), puis
Wikimedia Commons pour l'adresse de la miniature, l'auteur et la licence de chaque photo. Les photos de
Commons sont sous licence libre (CC BY, CC BY-SA, domaine public…) : l'application affiche toujours
l'auteur et la licence, avec un lien vers la page de la photo.

Table produite
    photos_communes  codeinsee, image_url (miniature 640 px), page_url, auteur, licence

Les photos ne sont pas copiées : l'application affiche la miniature servie par Wikimedia. Sans cette
table, l'application dessine un paysage à la place.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, RAW  # noqa: E402

UA = {"User-Agent": "EchappeesEnTrain/1.0 (projet etudiant open data, defi Tourisme en train)"}
SPARQL = "https://query.wikidata.org/sparql"
COMMONS = "https://commons.wikimedia.org/w/api.php"
LARGEUR = 640
# Commons donne certains noms de licence en anglais.
LICENCES_FR = {"Public domain": "domaine public", "Copyrighted free use": "usage libre"}


def lire_json(url: str, params: dict) -> dict:
    req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def texte(valeur: str | None) -> str | None:
    """Champ HTML de Commons (auteur) → texte court."""
    if not valeur:
        return None
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", valeur))).strip()
    return t[:80] + "…" if len(t) > 80 else t or None


with duckdb.connect(str(DB_PATH), read_only=True) as con:
    insee = sorted(c for (c,) in con.execute(
        "SELECT DISTINCT codeinsee FROM gares WHERE in_aura AND codeinsee IS NOT NULL").fetchall())

# 1. Wikidata : une image par commune (la première par ordre alphabétique si la commune en a plusieurs).
valeurs = " ".join(f'"{c}"' for c in insee)
res = lire_json(SPARQL, {"format": "json", "query":
                         f"SELECT ?insee ?image WHERE {{ VALUES ?insee {{ {valeurs} }} "
                         f"?c wdt:P374 ?insee ; wdt:P18 ?image . }}"})
fichiers: dict[str, str] = {}
for b in sorted(res["results"]["bindings"], key=lambda b: b["image"]["value"]):
    nom = urllib.parse.unquote(b["image"]["value"].split("Special:FilePath/")[1])
    fichiers.setdefault(b["insee"]["value"], nom)

# 2. Commons : miniature, page, auteur et licence, par lots de 50 fichiers.
infos: dict[str, dict] = {}
noms = sorted(set(fichiers.values()))
for i in range(0, len(noms), 50):
    lot = noms[i:i + 50]
    q = lire_json(COMMONS, {"action": "query", "format": "json", "prop": "imageinfo",
                            "iiprop": "url|extmetadata", "iiurlwidth": LARGEUR,
                            "titles": "|".join(f"File:{n}" for n in lot)})["query"]
    normal = {n["to"]: n["from"] for n in q.get("normalized", [])}
    for page in q["pages"].values():
        if "imageinfo" not in page:
            continue
        ii, meta = page["imageinfo"][0], page["imageinfo"][0].get("extmetadata", {})
        titre = normal.get(page["title"], page["title"]).removeprefix("File:")
        infos[titre] = {"image_url": (ii.get("thumburl") or ii["url"]).split("?")[0], "page_url": ii["descriptionurl"],
                        "auteur": texte(meta.get("Artist", {}).get("value")),
                        "licence": LICENCES_FR.get(lic := texte(meta.get("LicenseShortName", {}).get("value")), lic)}
    time.sleep(0.5)

lignes = [{"codeinsee": c, **infos[n]} for c, n in fichiers.items() if n in infos and infos[n]["licence"]]
df = pd.DataFrame(lignes, columns=["codeinsee", "image_url", "page_url", "auteur", "licence"])
brut = RAW / "photos.json"
brut.write_text(json.dumps(lignes, ensure_ascii=False, indent=1))

# 3. Écriture sur une copie remplacée d'un coup (voir etl/profils.py).
tmp = DB_PATH.with_suffix(".tmp")
shutil.copyfile(DB_PATH, tmp)
with duckdb.connect(str(tmp)) as con:
    con.execute("CREATE OR REPLACE TABLE photos_communes AS SELECT * FROM df")
    con.execute("DELETE FROM sources WHERE source = 'Photos des communes'")
    con.execute("INSERT INTO sources VALUES ('Photos des communes', 'photos.json', 'https://www.wikidata.org', "
                "'Wikidata et Wikimedia Commons', 'CC0 (Wikidata) ; licence de chaque photo indiquée dans "
                "l''application', ?, ?)", [brut.stat().st_size, time.strftime("%Y-%m-%dT%H:%M:%S")])
os.replace(tmp, DB_PATH)
print(f"photos_communes : {len(df)} communes sur {len(insee)} ont une photo")
