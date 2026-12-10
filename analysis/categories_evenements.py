"""Catégories d'événements et règles de mots-clés (partie D du livrable 3).

DATAtourisme décrit mal les événements : un quart n'a qu'un type générique (« SportsEvent » posé sur un
atelier de Noël). On définit huit catégories lisibles par un voyageur, et des règles qui étiquettent
automatiquement les cas évidents. Ces étiquettes servent à entraîner le classifieur de 05_evenements.py.
"""

from __future__ import annotations

import re

CATEGORIES = {
    "M": "Marchés et brocantes",
    "S": "Spectacles, concerts, cinéma",
    "V": "Visites et expositions",
    "A": "Ateliers et rencontres",
    "J": "Jeux et animations en famille",
    "F": "Fêtes, repas, soirées",
    "P": "Sport et plein air",
    "X": "Hors sujet touristique",
}

# Types DATAtourisme trop vagues pour dire ce que l'on vient faire.
TYPES_GENERIQUES = {"EntertainmentAndEvent", "SportsEvent", "CulturalEvent", "SaleEvent", "SocialEvent",
                    "LocalAnimation", "Product"}

# Types précis, du plus au moins discriminant.
TYPES_PRECIS = [
    ("S", {"Concert", "Opera", "ScreeningEvent", "Festival"}),
    ("M", {"Market", "GarageSale", "BricABrac", "FairOrShow"}),
    ("V", {"Exhibition", "Visit", "OpenDay"}),
    ("S", {"TheaterEvent", "ShowEvent"}),
    ("A", {"Conference", "ArtistSigning", "Reading", "TrainingWorkshop"}),
    ("P", {"SportsCompetition"}),
    ("J", {"Game"}),
]

# Ordre = priorité. Appliquées au titre, puis à la description si le titre ne dit rien.
REGLES = [
    ("X", r"don d[eu] sang|collecte de sang|\boffres? d"),
    ("A", r"atelier|\bstage|\bcours d|initiation|conférence|yoga|médit|relaxation|dédicace|rencontre|masterclass|sophro|sensoriel"),
    ("S", r"concert|spectacle|théâtre|comédie|\bciné|\bfilm|projection|opéra|choral|cirque|cabaret|humour|récital|"
          r"orchestre|festival|impro|marionnette|one ?wom[ae]n|one ?man"),
    ("F", r"réveillon|sylvestre|nouvel an|jour de l.an|repas|dîner|dansant|karaok|apéro|\bbal\b|menus?\b|milonga"),
    ("M", r"marché|brocante|braderie|vide.grenier|bourse|\bvente|\bfoire|boutique|\bpuces|commande d"),
    ("V", r"exposition|\bexpo\b|visite|musée|crèche|vernissage|portes ouvertes"),
    ("J", r"\bjeux?\b|loto|belote|\bconte|père noël|ludothèque|histoires|lecture|mascotte|en famille|escape|"
          r"calèche|parade|animaux|les vacances|\bferme\b|lutins"),
    ("P", r"rando|balade|\bcourse|trail|\bski|\bmarche\b|raquette|\bluge|corrida|tournoi|match|\bvélo|escalade|"
          r"flambeaux|équitation|orientation|cyclo"),
    ("F", r"soirée|\bfête\b"),
]


def generique(types) -> bool:
    return set(types) <= TYPES_GENERIQUES


def par_type(types) -> str | None:
    t = set(types)
    return next((c for c, cibles in TYPES_PRECIS if t & cibles), None)


def par_regle(nom: str, description: str | None) -> str | None:
    for texte in (nom, description):
        if not isinstance(texte, str):
            continue
        for cat, motif in REGLES:
            if re.search(motif, texte, re.IGNORECASE):
                return cat
    return None
