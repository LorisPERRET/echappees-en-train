# Échappées en train — SAÉ Open Data (ISIMA FISA 3, groupe 2)

Défi Open Data University « Tourisme en train » : depuis une gare d'Auvergne-Rhône-Alpes et une date,
montrer les destinations AURA atteignables en train direct, avec la durée, les horaires et ce qu'il y a à
visiter autour de la gare d'arrivée (événements du jour compris). Story map de l'équipe : tableau Miro
« SAE Open Data Train ».

## Installation

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Données

```bash
.venv/bin/python etl/download.py          # télécharge les sources manquantes dans data/raw/
.venv/bin/python etl/download.py --force  # met tout à jour
```

Le fichier `data/raw/manifest.json` (versionné) trace l'URL, le producteur, la licence et la date de chaque fichier.

| Source | Producteur | Licence |
|---|---|---|
| Gares de voyageurs | SNCF | ODbL |
| Horaires GTFS | SNCF | ODbL |
| DATAtourisme (région ARA) | ADN Tourisme | Licence Ouverte 2.0 |
| Régularité mensuelle TER / TGV / Intercités, fréquentation des gares | SNCF | ODbL |
| Retards observés, train par train et arrêt par arrêt (`etl/retards.py`) | Train Nomade, d'après le temps réel SNCF | ODbL |

ODbL impose de citer la source et de partager à l'identique les bases dérivées.

## Pipeline

```bash
.venv/bin/python etl/download.py   # 1. import des sources brutes
.venv/bin/python etl/build.py      # 2. normalisation + stockage → data/processed/escapades.duckdb (~2 s)
.venv/bin/python etl/checks.py     # 3. contrôles de qualité et scénarios d'acceptation
.venv/bin/python etl/retards.py    # 4. retard moyen de chaque liaison (à relancer après build.py)
```

Tables de `escapades.duckdb` :

| Table | Contenu | Clé |
|---|---|---|
| `gares` | référentiel SNCF + fréquentation 2025, `in_aura` | `uic` |
| `dessertes` | chaque couple gare A → gare B (A et B en AURA) desservi par un même train : départ, arrivée, durée, mode, ligne, distance | `trip_id, uic_o, uic_d` |
| `circulations` | jours de circulation de chaque service GTFS (07/12/2026 → 31/05/2027) | `service_id, date` |
| `lieux` | lieux DATAtourisme AURA dédoublonnés : thème, type lisible, adresse, description, site web | `id_lieu` |
| `lieux_gares` | lieu ↔ gare à moins de 5 km (vol d'oiseau) | `uic, id_lieu` |
| `evenements` | périodes des événements (visibles seulement les jours concernés) | `id_lieu, debut, fin` |
| `regularite_ter` / `regularite_od` | régularité mensuelle TER AURA / TGV et Intercités par liaison | `date, …` |
| `retards` | retard moyen à l'arrivée de chaque liaison directe, sur huit semaines glissantes | `uic_o, uic_d` |
| `sources` | provenance, licence et date de téléchargement | `source` |

`app/requetes.py` expose les requêtes de l'application (`destinations`, `trains`, `lieux_autour`, `gares_aura`, `sources`).

### Thèmes des lieux

Les lieux sont classés à partir de leurs types DATAtourisme les plus précis (`etl/config.py`) :
Musées & expositions, Patrimoine, Nature & panoramas, Randonnées & balades, Activités & loisirs,
Terroir & savoir-faire, Événements (comptés comme **visites**), puis Restauration, Hébergement et
Services & équipements (consultables, non comptés). Les types parents de DATAtourisme sont trop larges :
un bar y est un « lieu de loisirs », une médiathèque un « site culturel ».

## Application

```bash
.venv/bin/streamlit run app/app.py
```

Parcours (story map Miro) : choisir sa gare, sa date et son heure → voir les destinations directes sur la
carte et sur le schéma de ligne → ouvrir une destination (trains aller et retour, temps sur place) →
cocher les lieux à visiter et les événements autour de la gare → télécharger le programme de l'escapade.

## Analyses (livrable 3)

```bash
cd analysis
../.venv/bin/python 01_typologie.py   # profils touristiques des gares (k-means)
../.venv/bin/python 02_pepites.py     # gares peu fréquentées au regard de leur desserte (~1 min)
../.venv/bin/python 03_regularite.py  # régularité TER : saisonnalité et prévision
../.venv/bin/python 04_exploration.py # analyses univariée et bivariée (après 01)
../.venv/bin/python 05_evenements.py  # genre des événements, appris sur leur texte (~1 min)
```

Figures dans `docs/figures/`, résultats chiffrés dans `docs/resultats/`.

L'application utilise ces résultats (profils, pépites, genre des événements, page « Analyses »). Après
01, 02 et 05, les ajouter à la base, puis redémarrer l'application :

```bash
.venv/bin/python etl/profils.py       # profils_gares, pepites, frequentation, categories_evenements
```

Une photo par commune de gare (Wikidata et Wikimedia Commons, auteur et licence affichés) :

```bash
.venv/bin/python etl/photos.py        # table photos_communes
```

## Déploiement

GitHub Actions (`.github/workflows/donnees.yml`) reconstruit et contrôle la base chaque lundi, puis la
publie dans la release `donnees`. L'application, sur Streamlit Community Cloud, la télécharge via le
secret `ESCAPADES_DB_URL`. Étapes détaillées et texte de la réutilisation data.gouv.fr :
[docs/deploiement.md](docs/deploiement.md).

## Arborescence

```
etl/        scripts d'extraction et de transformation
analysis/   exploration et analyses (livrable 3)
data/annotations/  280 événements étiquetés à la main (entraînement et test du classifieur)
app/        application web (Streamlit) et ses dépendances de production
data/raw/   données brutes (non versionnées, sauf le manifest)
data/processed/  tables produites par l'ETL (non versionnées)
docs/       bilan de faisabilité, figures, captures, livrables (HTML → PDF)
.github/    workflow de mise à jour hebdomadaire des données
```

## État

- Phase 0 terminée : voir [docs/bilan-faisabilite.md](docs/bilan-faisabilite.md).
- Phase 1 terminée : base construite, tous les contrôles de `etl/checks.py` passent.
- Phase 2 terminée : application V1 (trains directs) fonctionnelle.
- Livrables 2 à 5 : `docs/livrables/` ; déploiement préparé, publication à faire (voir `docs/deploiement.md`).
- Hors périmètre (décision d'équipe du 8/12) : prix et vélo.
