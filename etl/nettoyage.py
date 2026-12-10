"""Nettoyage des textes et des dates DATAtourisme (pré-traitement, livrable 3).

Deux défauts de la source :

1. Accents perdus. Dans la colonne « commune » de l'export régional, les caractères accentués ont été
   remplacés par des « � » avant publication (« Montlu��on »). On retrouve le mot d'origine en le
   comparant aux mêmes mots intacts ailleurs dans le fichier (adresses, descriptions).
2. Marchés hebdomadaires. La plupart sont publiés avec une seule période du 1er janvier au 31 décembre :
   pris au pied de la lettre, ils ont lieu tous les jours. On lit le jour de la semaine dans le texte.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

PERDU = "�"
# Un mot : lettres, chiffres, apostrophes et caractères non ASCII (dont « � »).
_MOT = re.compile(r"[A-Za-z0-9'\u0080-￿]+")


def _patron(mot: str) -> str:
    """« Montlu��on » et « Montluçon » → « montlu?on » : chaque caractère non ASCII devient « ? »."""
    mot = re.sub(PERDU + "{2,3}", "?", mot.lower())
    return re.sub(r"[^\x00-\x7f]", "?", mot)


class ReparateurAccents:
    """Répare les mots abîmés à partir du vocabulaire intact d'un corpus."""

    def __init__(self, textes):
        freq = Counter(m for t in textes if isinstance(t, str) for m in _MOT.findall(t)
                       if PERDU not in m and not m.isascii())
        self._mots = defaultdict(Counter)
        for mot, n in freq.items():
            self._mots[_patron(mot)][mot] += n

    def mot(self, mot: str) -> str:
        if PERDU not in mot:
            return mot
        candidats = self._mots.get(_patron(mot))
        if not candidats:
            return mot
        debut = mot[:1]
        # À patron égal, on préfère un mot qui garde la même casse au début.
        meilleur = max(candidats, key=lambda c: (c[:1] == debut or debut == PERDU, candidats[c]))
        return meilleur.upper() if mot.isupper() and len(mot) > 3 else meilleur

    def texte(self, t):
        if not isinstance(t, str) or PERDU not in t:
            return t
        t = _MOT.sub(lambda m: self.mot(m.group()), t)
        # Dernier recours : « é » est de loin le caractère accentué le plus fréquent en français ;
        # un groupe isolé (tiret long, espace insécable…) devient une espace.
        t = re.sub(rf"(?<=\w){PERDU}{{2}}(?=(?:re|ne|le|che|ve)s?\b)", "è", t)
        t = re.sub(rf"(?<!\w){PERDU}{{2}}(?=\w)", "É", t)
        t = re.sub(rf"(?<=\w){PERDU}{{2}}", "é", t)
        return re.sub(rf"{PERDU}+", " ", t)


_JOURS = {"lundi": 1, "mardi": 2, "mercredi": 3, "jeudi": 4, "vendredi": 5, "samedi": 6, "dimanche": 7}
_J = "|".join(_JOURS)
DUREE_RECURRENT_J = 60  # au-delà, une période décrit une saison ou une année, pas un événement


def jours_semaine(texte: str | None) -> list[int] | None:
    """Jours de la semaine cités (1 = lundi … 7 = dimanche) ; None si aucun.
    « du mardi au samedi » → [2, 3, 4, 5, 6] ; « tous les jours sauf le lundi » → [2, …, 7]."""
    t = (texte or "").lower()
    if re.search(r"tous les jours|7 ?j(ours)?(/| sur )7", t):
        sauf = re.search(rf"sauf (?:le |les )?({_J})", t)
        return [j for j in range(1, 8) if not sauf or j != _JOURS[sauf.group(1)]]
    jours = set()
    for a, b in re.findall(rf"\b(?:du )?({_J})s? au ({_J})s?\b", t):
        i, f = _JOURS[a], _JOURS[b]
        jours |= set(range(i, f + 1)) if i <= f else set(range(i, 8)) | set(range(1, f + 1))
    jours |= {_JOURS[j] for j in re.findall(rf"\b({_J})s?\b", t)}
    return sorted(jours) or None
