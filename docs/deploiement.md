# Déploiement et publication

Ce guide décrit les étapes, dans l'ordre, pour mettre Échappées en train en ligne et publier la
réutilisation sur data.gouv.fr. Les étapes 1, 3 et 4 demandent un compte (GitHub, Streamlit, data.gouv.fr)
et sont faites par un membre de l'équipe.

## 1. Publier le code sur GitHub

1. Créer un dépôt **public** (par exemple `echappees-en-train`) sur le compte d'un membre ou d'une organisation d'équipe.
2. Le dépôt de travail est sur le GitLab de l'ISIMA, privé. Streamlit Community Cloud ne déploie que depuis GitHub,
   et le workflow de l'étape 2 est un workflow GitHub Actions : il faut donc une copie publique sur GitHub.
3. Pousser le dépôt local. La base et les fichiers bruts ne sont pas versionnés (`.gitignore`) : ils sont
   reconstruits par le workflow.

## 2. Construire et publier la base (GitHub Actions)

Le workflow `.github/workflows/donnees.yml` tourne chaque lundi à 4 h UTC et à la demande :

```text
download.py → build.py → checks.py → analyses 01, 02 et 05 → profils.py → photos.py → retards.py → release « donnees » (escapades.duckdb + manifest.json)
```

Après le premier push : onglet **Actions** → **Données** → **Run workflow**. Si un contrôle qualité
échoue, rien n'est publié et l'application garde la base précédente.

Adresse de la base une fois publiée :

```text
https://github.com/<compte>/<dépôt>/releases/download/donnees/escapades.duckdb
```

## 3. Déployer l'application (Streamlit Community Cloud)

1. Sur share.streamlit.io : **Create app** → dépôt GitHub, branche principale, fichier `app/app.py`.
2. **Advanced settings** → Python 3.13 ; dans **Secrets** :

   ```toml
   ESCAPADES_DB_URL = "https://github.com/<compte>/<dépôt>/releases/download/donnees/escapades.duckdb"
   ```

3. Les dépendances sont lues dans `app/requirements.txt` (application seule, `duckdb` épinglé sur la
   version qui construit la base en CI).

Au démarrage, `app/requetes.py` télécharge la base si elle est absente ou a plus d'un jour ; les caches
de l'application expirent aussi au bout d'un jour. Une nouvelle base publiée le lundi est donc en ligne
au plus tard le mardi, sans redéploiement.

## 4. Publier la réutilisation sur data.gouv.fr

Sur data.gouv.fr, connecté : **Publier sur data.gouv.fr** → **Une réutilisation**.

| Champ | Valeur |
|---|---|
| Titre | Échappées en train : où partir en train direct depuis sa gare en Auvergne-Rhône-Alpes |
| Lien | adresse de l'application Streamlit |
| Type | Application |
| Thématique | Transports et mobilités (ou Culture et loisirs) |
| Image | `docs/captures/01_accueil.png` |
| Mots-clés | tourisme, train, ter, auvergne-rhone-alpes, open-data-university, tourisme-en-train |

Description proposée (Markdown) :

```markdown
Échappées en train aide à choisir une sortie à la journée sans voiture en Auvergne-Rhône-Alpes.
On choisit sa gare, le jour et l'heure de départ : l'application montre toutes les destinations
de la région atteignables en train direct, avec l'heure d'arrivée, le nombre de trains dans la journée
et ce qu'il y a à visiter à pied depuis la gare d'arrivée (musées, patrimoine, nature, randonnées,
terroir, événements du jour), ainsi que le retard moyen du trajet. On choisit ses trains aller et retour et ses visites, et on repart
avec un programme.

Réalisée par des étudiants de l'ISIMA (Clermont-Ferrand) dans le cadre du défi « Tourisme en train »
de l'Open Data University.

Données : horaires théoriques SNCF (GTFS), gares de voyageurs, fréquentation en gares et régularité
mensuelle TER (SNCF, ODbL) ; retards des trains : Train Nomade (https://trainnomade.fr), d'après
le temps réel SNCF Voyageurs (ODbL) ; DATAtourisme, extraction Auvergne-Rhône-Alpes (ADN Tourisme,
Licence Ouverte 2.0) ; photos des communes : Wikidata et Wikimedia Commons
(auteur et licence de chaque photo indiqués dans l'application). La base dérivée est reconstruite chaque semaine et publiée sous ODbL.

Code source : <adresse du dépôt GitHub>
```

Jeux de données à associer (champ « Jeux de données utilisés ») :

- DATAtourisme, la plateforme nationale des données touristiques ;
- Horaires des lignes TER, TGV et Intercités SNCF (GTFS) ;
- Gares de voyageurs ;
- Fréquentation en gares ;
- Régularité mensuelle TER ;
- Retards observés des trains SNCF, train par train et arrêt par arrêt (Train Nomade).

## Licences

- Les données SNCF sont sous **ODbL** : la base dérivée (`escapades.duckdb`) doit rester sous ODbL,
  avec mention des sources. Elle est publiée telle quelle dans la release, avec son `manifest.json`.
- DATAtourisme est sous **Licence Ouverte 2.0** : mention de la source (ADN Tourisme / DATAtourisme)
  dans l'application, rubrique « Sources et fraîcheur des données ».
- Les photos viennent de Wikimedia Commons (CC BY, CC BY-SA, CC0, domaine public) : elles ne sont pas
  copiées, et chaque affichage indique l'auteur et la licence, avec un lien vers la page de la photo.
- Licence du code : à choisir par l'équipe avant publication (MIT par exemple), dans un fichier `LICENSE`.
