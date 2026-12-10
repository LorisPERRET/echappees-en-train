# Bilan de faisabilité — Phase 0 (8/12/2026)

> **Mise à jour 8/12 :** l'équipe a retiré les prix et le vélo du périmètre. Les §4 (aménagements
> cyclables) et les mentions de prix ci-dessous ne sont plus d'actualité.

Périmètre : Auvergne-Rhône-Alpes (ARA), trajets **directs** uniquement, jour type = mardi 15/12/2026.
Chiffres produits par `analysis/00_exploration.py` sur les données téléchargées le 8/12 (`data/raw/manifest.json`).

## Verdict

**Le MVP « Échappées en train » est faisable avec les données ouvertes.** Les trois briques du livrable 1
(train, tourisme, vélo) se joignent correctement. Une promesse du livrable 1 doit être reformulée :
la régularité n'existe **pas par ligne TER** (voir §5).

## 1. Gares de voyageurs (SNCF, ODbL)

- 2 792 gares, coordonnées et code UIC toujours renseignés. **329 en ARA** (15 A, 132 B, 181 C).
- Pas de colonne région : on la déduit du code INSEE (département).
- 11 gares ont plusieurs codes UIC (`87318964;87981902`) et plusieurs segments (`A;A`) → à éclater à l'ETL.

## 2. Horaires GTFS SNCF (ODbL)

- Validité 07/12/2026 → 31/05/2027. 599 lignes train + 114 lignes de cars TER. Pas de `calendar.txt` :
  les jours de circulation sont dans `calendar_dates.txt` uniquement.
- 9 770 trains circulent le jour type → **52 666 liaisons directes gare → gare** (durée minimale + nb de trains/jour),
  calculées en ~2 s avec DuckDB. Pas besoin de l'API Navitia pour le MVP.
- Jointure avec le référentiel des gares par code UIC (8 derniers caractères de `StopArea:OCE87xxxxxx`) :
  les arrêts non retrouvés sont presque tous des arrêts de car ou des gares étrangères.

| Depuis | gares en direct | < 1 h | < 2 h | < 3 h | < 4 h |
|---|---|---|---|---|---|
| Clermont-Ferrand | 105 | 35 | 55 | 66 | 81 |
| Lyon Part-Dieu | 188 | 59 | 107 | 136 | 170 |

→ La carte « gares atteignables en moins de 2 h / 3 h / 4 h » est directement constructible.

## 3. DATAtourisme ARA (Licence Ouverte 2.0)

- 59 231 POI, coordonnées toujours présentes. 1 172 doublons d'URI à dédoublonner.
- Catégories exploitables (colonne `Categories_de_POI`, suffixe après `#`) : `SportsAndLeisurePlace` 14 800,
  `CulturalSite` 6 580, `Accommodation` 6 153, `WalkingTour` 1 708, `ReligiousSite` 1 620…
  → on regroupera en ~6 familles (nature/sport, culture/patrimoine, hébergement, restauration, événements, itinéraires).
- **27 % des POI sont à moins de 2 km d'une gare ARA, 44 % à moins de 5 km.** 324/329 gares ont au moins un POI à 2 km
  (médiane 18). Top : Vichy 963, Valence 752, Lyon St-Paul 650, Le Puy 413, Chamonix 304.
- ⚠️ **Horaires d'ouverture vides à 89 %** → on ne peut pas promettre « horaires, tarifs » comme dans le livrable 1.
- ⚠️ Le fichier source contient des caractères perdus (`2 ��toiles`) dans `Classements_du_POI` (4 248 lignes)
  → récupérable par regex (`(\d) .*toiles` → « N étoiles »).

## 4. Aménagements cyclables Geovelo (ODbL)

- 420 958 tronçons France, dont **55 071 en ARA (≈ 9 160 km)** : bandes 13 459, pistes 11 524, **voies vertes 8 400**.
- 318/329 gares ARA ont des aménagements à moins de 5 km (médiane 20 km cumulés).
- Le type d'aménagement (`ame_d`/`ame_g`) permet un indicateur « vélo sûr » (voie verte + piste > bande).

## 5. Régularité SNCF (ODbL)

| Jeu | Granularité | Période |
|---|---|---|
| TER | **région × mois** (ARA, et avant 2016 Auvergne / Rhône-Alpes) | 2013-01 → 2026-10 |
| TGV (AQST) | **liaison origine-destination × mois** — en ARA : Lyon PD, Grenoble, Chambéry, Annecy, Valence TGV | 2018-01 → 2026-09 |
| Intercités | liaison × mois | 2014-01 → 2026-05 |

> **Mise à jour du 10/12/2026.** Un jeu ouvert archive les retards train par train depuis le 22/10/2026 (Train Nomade,
> ODbL). L'application s'en sert pour le retard moyen de chaque trajet (`etl/retards.py`).

⚠️ **La SNCF ne publie pas de régularité par ligne TER.** Le « retard moyen par ligne » du livrable 1 devient :
régularité **par liaison** pour TGV/Intercités, **régionale** pour le TER. Le GTFS-RT ne fournit que du temps réel,
sans historique : il est écarté du MVP.

## Conséquences pour la suite (Phase 1)

1. Table `liaisons` (GTFS) : à généraliser à toutes les gares de départ, en ajoutant la distance (pour le CO₂).
2. Table `poi` dédoublonnée et regroupée par familles, rattachée à la gare la plus proche (distance en m).
3. Table `velo_gare` : km d'aménagements par type dans un rayon de 5 km.
4. Table `regularite` : TER régional + TGV/Intercités par liaison, sur les 12 derniers mois.
5. Profils *Classique / Sûr / Touristique* = pondérations différentes de (durée, régularité, offre touristique, vélo).

Données à ajouter si le temps le permet : facteurs CO₂ ADEME (train/voiture/avion), fréquentation des gares,
« communes touristiques / stations classées » pour le score « destination méconnue » (livrable 3).
