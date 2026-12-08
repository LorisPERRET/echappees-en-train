"""Téléchargement des jeux de données bruts du projet (Phase 0).

Usage :
    python etl/download.py            # télécharge tout ce qui manque
    python etl/download.py --force    # retélécharge tout
    python etl/download.py gares gtfs # seulement certaines sources

Les URL des ressources DATAtourisme changent à chaque mise à jour
(horodatage dans l'URL) : on les résout via l'API data.gouv.fr à chaque exécution
pour toujours récupérer la version la plus récente.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "manifest.json"

REGION = "ara"  # Auvergne-Rhône-Alpes (code utilisé par DATAtourisme)

DATAGOUV_API = "https://www.data.gouv.fr/api/1/datasets/{}/"
SNCF_EXPORT = (
    "https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/"
    "{}/exports/csv?delimiter=%3B&use_labels=false"
)


def datagouv_resource(dataset: str, match) -> tuple[str, str]:
    """Renvoie (url, titre) de la 1re ressource du jeu `dataset` satisfaisant `match`.

    Les ressources sont triées par l'API de la plus récente à la plus ancienne.
    """
    resp = requests.get(DATAGOUV_API.format(dataset), timeout=60)
    resp.raise_for_status()
    for res in resp.json()["resources"]:
        if match(res):
            return res["url"], res["title"]
    raise LookupError(f"Aucune ressource correspondante dans {dataset}")


def src_gares():
    return SNCF_EXPORT.format("gares-de-voyageurs"), "gares-de-voyageurs.csv", "ODbL", "SNCF"


def src_gtfs():
    url = "https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip"
    return url, "sncf-gtfs.zip", "ODbL", "SNCF"


def src_datatourisme():
    url, _ = datagouv_resource(
        "5b598be088ee387c0c353714",
        lambda r: r["title"] == f"datatourisme-reg-{REGION}.csv",
    )
    return url, f"datatourisme-{REGION}.csv", "Licence Ouverte 2.0", "ADN Tourisme"


def src_sncf(dataset_id: str):
    """Jeu publié sur ressources.data.sncf.com (export CSV complet)."""
    return lambda: (SNCF_EXPORT.format(dataset_id), f"{dataset_id}.csv", "ODbL", "SNCF")


SOURCES = {
    "gares": src_gares,
    "gtfs": src_gtfs,
    "datatourisme": src_datatourisme,
    "regularite_ter": src_sncf("regularite-mensuelle-ter"),
    "regularite_tgv": src_sncf("regularite-mensuelle-tgv-aqst"),
    "regularite_intercites": src_sncf("regularite-mensuelle-intercites"),
    "frequentation": src_sncf("frequentation-gares"),
}


def download(url: str, dest: Path) -> int:
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        size = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                size += len(chunk)
                print(f"\r  {size / 1e6:8.1f} Mo", end="", flush=True)
    print()
    tmp.replace(dest)
    return size


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="*", help=f"sources parmi {', '.join(SOURCES)} (défaut : toutes)")
    parser.add_argument("--force", action="store_true", help="retélécharger même si le fichier existe")
    args = parser.parse_args()
    unknown = set(args.sources) - set(SOURCES)
    if unknown:
        parser.error(f"source(s) inconnue(s) : {', '.join(sorted(unknown))}")

    RAW.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
    failed = []

    for name in args.sources or SOURCES:
        try:
            url, filename, licence, producer = SOURCES[name]()
        except Exception as exc:  # résolution d'URL
            print(f"[{name}] ÉCHEC résolution : {exc}")
            failed.append(name)
            continue
        dest = RAW / filename
        if dest.exists() and not args.force:
            print(f"[{name}] déjà présent : {dest.name}")
            continue
        print(f"[{name}] {url}")
        try:
            size = download(url, dest)
        except Exception as exc:
            print(f"[{name}] ÉCHEC téléchargement : {exc}")
            failed.append(name)
            continue
        manifest[name] = {
            "file": filename,
            "url": url,
            "producer": producer,
            "licence": licence,
            "size_bytes": size,
            "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

    if failed:
        print("Sources en échec :", ", ".join(failed))
        return 1
    print("OK — manifest :", MANIFEST.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
