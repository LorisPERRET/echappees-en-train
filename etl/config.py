"""Paramètres partagés par l'ETL et l'application."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
DB_PATH = PROCESSED / "escapades.duckdb"

# Périmètre (Miro, « Cadrer ») : départ et destination en Auvergne-Rhône-Alpes.
ARA_DEPTS = ("01", "03", "07", "15", "26", "38", "42", "43", "63", "69", "73", "74")
L93 = 2154  # Lambert 93 (mètres) pour les distances

# Modes ferroviaires retenus, tels qu'encodés dans les stop_id du GTFS SNCF
# (StopPoint:OCE<mode>-<UIC>). Les cars TER et navettes sont exclus : on parle de trains.
MODES_TRAIN = ("Train TER", "TramTrain", "TGV INOUI", "OUIGO", "INTERCITES",
               "INTERCITES de nuit", "ICE", "Lyria", "Train")

# Rayon de rattachement lieu → gare, à vol d'oiseau. La distance n'est PAS une durée de marche.
RAYON_LIEUX_M = 5_000
RAYON_A_PIED_M = 1_500

# Régions TER (jeu de régularité) couvrant l'actuelle Auvergne-Rhône-Alpes.
REGIONS_TER_ARA = ("Auvergne-Rhône-Alpes", "Auvergne", "Rhône Alpes")

# Retards observés (etl/retards.py) : fenêtre glissante, plafond d'un retard, trains minimum par liaison.
FENETRE_RETARDS_J = 56
RETARD_PLAFOND_MIN = 120
TRAINS_MIN_RETARD = 30

# --------------------------------------------------------------------------- thèmes des lieux
# Classement à partir des types DATAtourisme les plus précis (le CSV liste aussi les ancêtres,
# trop larges : un bar est un « SportsAndLeisurePlace », une bibliothèque un « CulturalSite »).
# Le premier thème dont un type correspond l'emporte : l'ordre compte.
THEMES: list[tuple[str, set[str]]] = [
    ("Événements", {"EntertainmentAndEvent"}),
    ("Hébergement", {"Accommodation"}),
    ("Restauration", {"FoodEstablishment"}),
    ("Musées & expositions", {"Museum", "ArtGalleryOrExhibitionGallery", "InterpretationCentre"}),
    ("Nature & panoramas", {"NaturalHeritage", "ParkAndGarden", "PointOfView"}),
    ("Terroir & savoir-faire", {"TastingProvider", "Cellar", "LocalProductsShop", "Farm", "TeachingFarm",
                                "Producer", "Farmer", "CoveredMarket"}),
    ("Randonnées & balades", {"Tour"}),
    ("Patrimoine", {"ReligiousSite", "CityHeritage", "RemarkableBuilding", "TechnicalHeritage", "Castle",
                    "ArcheologicalSite", "Ruins", "DefenceSite", "RemembranceSite", "IndustrialSite", "Mill",
                    "Bridge", "Fountain", "WashHouse", "District", "Aqueduct", "Tower", "Palace", "Dungeon",
                    "Fort", "FortifiedCastle", "Abbey", "Convent", "Monastery", "Cloister", "Chartreuse",
                    "Commanderie", "RomanPath", "Calvary", "PigeonLoft", "Mine", "Lock"}),
    ("Activités & loisirs", {"ThemePark", "ZooAnimalPark", "AdventurePark", "SightseeingBoat", "TouristTrain",
                             "ViaFerrata", "EquestrianCenter", "TourismCableCar", "RailBike",
                             "SummerToboggan", "TobogganBobsleigh", "VivariumAquarium", "LeisureComplex",
                             "NauticalCentre", "DownhillSkiRun", "CrossCountrySkiTrail", "DogSleddingTrail",
                             "BalneotherapyCentre", "Spa", "Hammam", "Visit", "ActivityProvider",
                             "LeisureSportActivityProvider", "Beach", "MiniGolf", "IceSkatingRink",
                             "BowlingAlley", "Trampoline", "Casino", "GolfCourse"}),
]
THEME_DEFAUT = "Services & équipements"  # offices de tourisme, bibliothèques, stades, commerces…

# Équipements de proximité que DATAtourisme marque aussi « galerie » ou « loisirs » : jamais une
# visite, sauf site naturel (base de loisirs avec baignade) ou vrai centre d'art / musée (d'après le nom).
TYPES_EQUIPEMENT = {"Library", "Stadium", "Gymnasium", "TennisComplex", "BoulesPitch", "SwimmingPool"}
TYPES_SAUVEGARDE = {"NaturalHeritage", "Museum"}
NOMS_SAUVEGARDE = r"centre d.art|mus[ée]e|m[ée]moire"

# Thèmes proposés comme « visites » à l'arrivée. Restauration, hébergement et services restent
# consultables mais ne comptent pas comme visites.
THEMES_VISITE = ("Musées & expositions", "Patrimoine", "Nature & panoramas", "Randonnées & balades",
                 "Activités & loisirs", "Terroir & savoir-faire", "Événements")

# Libellé du type le plus parlant, pour la fiche lieu (premier type trouvé dans cet ordre).
LIBELLES_TYPES = {
    "Museum": "Musée", "ArtGalleryOrExhibitionGallery": "Galerie / exposition",
    "InterpretationCentre": "Centre d'interprétation", "Cathedral": "Cathédrale", "Basilica": "Basilique",
    "Abbey": "Abbaye", "Church": "Église", "Chapel": "Chapelle", "Castle": "Château",
    "FortifiedCastle": "Château fort", "Fort": "Fort", "Ruins": "Ruines", "ArcheologicalSite": "Site archéologique",
    "RemembranceSite": "Lieu de mémoire", "IndustrialSite": "Patrimoine industriel", "Mill": "Moulin",
    "Bridge": "Pont", "Fountain": "Fontaine", "District": "Quartier historique",
    "RemarkableBuilding": "Bâtiment remarquable", "CityHeritage": "Patrimoine urbain",
    "TechnicalHeritage": "Patrimoine technique", "ReligiousSite": "Site religieux",
    "Waterfall": "Cascade", "Lake": "Lac", "Volcano": "Volcan", "Gorge": "Gorges", "Glacier": "Glacier",
    "Peak": "Sommet", "Mountain": "Montagne", "Forest": "Forêt", "Beach": "Plage / baignade",
    "PointOfView": "Point de vue", "ParkAndGarden": "Parc / jardin", "NaturalHeritage": "Site naturel",
    "WalkingTour": "Randonnée pédestre", "CyclingTour": "Itinéraire vélo", "EducationalTrail": "Sentier découverte",
    "HorseTour": "Randonnée équestre", "RoadTour": "Circuit", "Tour": "Itinéraire",
    "ThemePark": "Parc de loisirs", "ZooAnimalPark": "Parc animalier", "AdventurePark": "Parc aventure",
    "ViaFerrata": "Via ferrata", "EquestrianCenter": "Centre équestre", "DownhillSkiRun": "Piste de ski",
    "CrossCountrySkiTrail": "Ski de fond", "SightseeingBoat": "Bateau promenade", "TouristTrain": "Train touristique",
    "TourismCableCar": "Téléphérique", "BalneotherapyCentre": "Thermes / balnéo", "Spa": "Spa",
    "Visit": "Visite guidée", "ActivityProvider": "Prestataire d'activités",
    "Cellar": "Cave / domaine", "TastingProvider": "Dégustation", "Farm": "Ferme", "TeachingFarm": "Ferme pédagogique",
    "LocalProductsShop": "Produits locaux", "CoveredMarket": "Halle / marché couvert",
    "Festival": "Festival", "Concert": "Concert", "TheaterEvent": "Théâtre", "ShowEvent": "Spectacle",
    "Exhibition": "Exposition", "Market": "Marché", "SportsEvent": "Événement sportif",
    "TraditionalCelebration": "Fête traditionnelle", "CulturalEvent": "Événement culturel",
    # Hébergement avant restauration : un hôtel-restaurant est classé « Hébergement ».
    "Hotel": "Hôtel", "Camping": "Camping", "Guesthouse": "Chambre d'hôtes", "RentalAccommodation": "Location",
    "Restaurant": "Restaurant", "BistroOrWineBar": "Bistrot / bar à vin", "CafeOrTeahouse": "Café / salon de thé",
    "Bakery": "Boulangerie", "BarOrPub": "Bar", "IceCreamShop": "Glacier",
    "TouristInformationCenter": "Office de tourisme", "Library": "Bibliothèque", "Cinema": "Cinéma",
}

# Profils types de voyageurs → catégories d'événements à leur proposer (livrable 3, partie D ; lettres :
# voir analysis/categories_evenements.py). C'est un choix de l'équipe, pas un résultat : aucune donnée
# ouverte ne dit qui va à quel événement.
PROFILS_TYPES = {
    "Curieux de culture": ("S", "V"),
    "Amateur de terroir": ("M", "F"),
    "En famille": ("J", "A", "S"),
    "Sportif, nature": ("P",),
    "Entre amis": ("F", "S", "M"),
}
