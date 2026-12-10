"""Charte graphique commune aux pages de l'application : couleurs, styles, profils touristiques."""

from __future__ import annotations

import streamlit as st

ENCRE, PAPIER, FILET, RAIL, GRIS = "#17324D", "#F7F9FB", "#D3DCE5", "#F2B705", "#5A6B7D"

# Un paysage en aplats par profil touristique (typologie du livrable 3) : couleur du sol, du ciel, motif.
AFFICHES = {
    "Montagne et activités": ("#1D4E6B", "#BFDCEB", "montagne"),
    "Randonnée": ("#2F5D3A", "#D6E8C9", "collines"),
    "Patrimoine et villes historiques": ("#7A2E2A", "#F3D9A4", "toits"),
    "Métropole culturelle": ("#23305E", "#F2B705", "ville"),
    "Animation et événements": ("#B8471E", "#FCE3B0", "fanions"),
    "Villes vertes (parcs, culture)": ("#3E6E2E", "#CFE6F2", "arbres"),
    "Terroir et savoir-faire": ("#5B2140", "#F6D7B8", "vignes"),
    "Offre limitée": ("#5A6B7D", "#DCE4EC", "collines"),
}
LIBELLE_PROFIL = {"Offre limitée": "Petite gare, peu de lieux recensés"}


def style() -> None:
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Big+Shoulders+Display:wght@800;900&family=Overpass:wght@400;600;800&display=swap');
html, body, [class*="css"], .stMarkdown, p, li, label {{ font-family: 'Atkinson Hyperlegible', sans-serif; }}
h1, h2, h3, .duree, .horaire {{ font-family: 'Overpass', sans-serif !important; color: {ENCRE}; }}
h1 {{ font-family: 'Big Shoulders Display', sans-serif !important; font-weight: 900; font-size: 3.2rem !important;
      letter-spacing: 0; line-height: 0.95; }}
.sous-titre {{ color: {GRIS}; font-size: 1.05rem; max-width: 70ch; margin-top: -0.6rem; }}

/* Schéma de ligne : un rail jaune vertical, un arrêt par destination. */
.ligne {{ position: relative; padding-left: 0; }}
.palier {{ font-family: 'Overpass', sans-serif; font-weight: 600; color: {GRIS}; font-size: 0.85rem;
           margin: 0.9rem 0 0.3rem 5.6rem; }}
.arret {{ display: grid; grid-template-columns: 4.2rem 1.4rem 1fr; align-items: start; min-height: 3.1rem; }}
.arret .duree {{ text-align: right; font-weight: 800; font-size: 1.05rem; padding-right: 0.5rem;
                 font-variant-numeric: tabular-nums; }}
.arret .troncon {{ position: relative; height: 100%; }}
.arret .troncon::before {{ content: ""; position: absolute; left: 50%; top: 0; bottom: 0; width: 6px;
                          transform: translateX(-50%); background: {RAIL}; }}
.arret .troncon::after {{ content: ""; position: absolute; left: 50%; top: 0.35rem; width: 14px; height: 14px;
                         transform: translateX(-50%); border-radius: 50%; background: white;
                         border: 3px solid var(--c); }}
.arret.choisi .troncon::after {{ background: {RAIL}; border-color: {ENCRE}; }}
.arret .nom {{ font-weight: 700; color: {ENCRE}; padding-left: 0.5rem; }}
.arret .detail {{ color: {GRIS}; font-size: 0.85rem; padding-left: 0.5rem; padding-bottom: 0.5rem; }}
.arret.choisi .nom {{ text-decoration: underline; text-decoration-color: {RAIL}; text-decoration-thickness: 3px; }}

.horaire {{ font-weight: 800; font-size: 1.6rem; font-variant-numeric: tabular-nums; }}
.pastille {{ display: inline-block; width: 0.7rem; height: 0.7rem; border-radius: 50%;
             margin-right: 0.35rem; vertical-align: baseline; }}
.note {{ color: {GRIS}; font-size: 0.85rem; }}
/* Horaires lisibles : Atkinson barre ses zéros, Overpass non. */
[role="radiogroup"] label p {{ font-family: 'Overpass', sans-serif; font-variant-numeric: tabular-nums; }}
.sous-titre .h {{ font-family: 'Overpass', sans-serif; }}

/* Moins de vide en haut de page et de barre latérale. */
[data-testid="stMainBlockContainer"] {{ padding-top: 2.2rem; }}
[data-testid="stSidebarHeader"] {{ height: 2.2rem; }}
[data-testid="stSidebarUserContent"] {{ padding-top: 0; }}
.marque {{ font-family: 'Overpass', sans-serif; font-weight: 800; font-size: 1.15rem; color: {ENCRE};
           border-left: 6px solid {RAIL}; padding-left: 0.6rem; line-height: 1.15; margin-bottom: 1rem; }}
.marque small {{ display: block; font-family: 'Atkinson Hyperlegible', sans-serif; font-weight: 400;
                 font-size: 0.8rem; color: {GRIS}; }}

/* Fiche destination */
.destination h2 {{ font-family: 'Big Shoulders Display', sans-serif !important; font-size: 3rem; font-weight: 900;
                   line-height: 0.95; margin: 0; padding: 0; }}
.destination .profil {{ color: {ENCRE}; font-weight: 700; margin: 0.35rem 0 0; }}
.decouvrir {{ display: inline-block; background: {RAIL}; color: {ENCRE}; font-family: 'Overpass', sans-serif;
              font-weight: 800; font-size: 0.78rem; padding: 0.1rem 0.45rem; border-radius: 3px; vertical-align: 0.15em; }}

/* Affiches : une par destination, le paysage dépend du profil touristique de la gare (livrable 3).
   Le bouton Streamlit, transparent, couvre toute l'affiche : elle est cliquable et atteignable au clavier. */
.affiche {{ border-radius: 4px; overflow: hidden; background: var(--fond); color: white; height: 20.5rem;
            display: flex; flex-direction: column; position: relative; transition: transform .15s ease; }}
.affiche > svg {{ display: block; width: 100%; height: 10.5rem; flex: none; }}
.affiche .photo {{ position: relative; height: 10.5rem; flex: none; background: var(--fond); }}
.affiche .photo img {{ display: block; width: 100%; height: 100%; object-fit: cover; }}
.affiche .credit {{ position: absolute; left: 0; right: 0; bottom: 0; padding: 0.9rem 0.6rem 0.25rem;
                    font-size: 0.62rem; color: white; text-align: right; white-space: nowrap; overflow: hidden;
                    text-overflow: ellipsis; background: linear-gradient(transparent, rgba(0, 0, 0, .55)); }}
.fiche-photo img {{ display: block; width: 100%; height: 13rem; object-fit: cover; border-radius: 4px; }}
.fiche-photo p {{ color: {GRIS}; font-size: 0.78rem; margin: 0.3rem 0 0; }}
.affiche .bas {{ padding: 0.6rem 0.9rem 0.75rem; display: flex; flex-direction: column; flex: 1; min-height: 0; }}
.affiche .titre {{ font-family: 'Big Shoulders Display', sans-serif !important; font-weight: 900; font-size: 2.1rem;
               line-height: 0.92; margin: 0; padding: 0 0 0.22em; color: white; overflow: hidden; display: -webkit-box;
               -webkit-line-clamp: 2; -webkit-box-orient: vertical; }}
.affiche .profil {{ font-size: 0.8rem; opacity: 0.88; margin-top: 0.2rem; }}
.affiche .info {{ margin-top: auto; display: flex; justify-content: space-between; font-size: 0.85rem; }}
.affiche .info b {{ font-family: 'Overpass', sans-serif; font-size: 0.98rem; }}
.affiche .retard {{ font-size: 0.8rem; opacity: 0.88; margin-top: 0.15rem; }}
.retard-fiche {{ color: {GRIS}; font-size: 0.9rem; margin: -0.4rem 0 0.6rem; }}
.affiche .decouvrir {{ position: absolute; top: 0.6rem; right: 0.6rem; }}
.affiche.choisie {{ outline: 4px solid {RAIL}; outline-offset: 3px; }}
[class*="st-key-affiche_"] {{ position: relative; margin-bottom: 0.9rem; }}
#fiche {{ scroll-margin-top: 4.5rem; }}
[class*="st-key-affiche_"] [data-testid="stElementContainer"]:has(button) {{ position: absolute; inset: 0; z-index: 2; }}
[class*="st-key-affiche_"] [data-testid="stElementContainer"]:has(button) * {{ width: 100%; height: 100%; }}
[class*="st-key-affiche_"] button {{ opacity: 0; cursor: pointer; }}
[class*="st-key-affiche_"]:hover .affiche {{ transform: translateY(-3px); }}
[class*="st-key-affiche_"]:has(button:focus-visible) .affiche {{ outline: 4px solid {ENCRE}; outline-offset: 3px; }}
@media (prefers-reduced-motion: reduce) {{ .affiche {{ transition: none; }} }}
.destination p {{ color: {GRIS}; margin: 0.2rem 0 0.4rem; }}
.pourquoi {{ border-left: 6px solid {RAIL}; padding-left: 0.8rem; margin-top: 0.8rem; max-width: 60ch; }}
.evenement {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.1rem 1.5rem; max-width: 60rem;
              border-bottom: 1px solid {FILET}; padding: 0.45rem 0; margin-bottom: 0.3rem; color: {ENCRE}; }}
.evenement span {{ color: {GRIS}; font-size: 0.9rem; }}
hr.section {{ border: 0; border-top: 1px solid {FILET}; margin: 2rem 0 1.2rem; }}
.sur-place {{ background: white; border: 1px solid {FILET}; border-left: 6px solid {RAIL};
              padding: 0.5rem 0.9rem; display: inline-block; margin-top: 0.4rem; }}

/* Thèmes : une étiquette par thème, jamais coupée en fin de ligne. */
.etiquettes {{ display: flex; flex-wrap: wrap; gap: 0.4rem; margin: 0.2rem 0 0.8rem; }}
.etiquettes > span {{ white-space: nowrap; background: white; border: 1px solid {FILET}; border-radius: 999px;
                    padding: 0.15rem 0.7rem 0.15rem 0.5rem; font-size: 0.9rem; }}
.etiquettes b {{ font-family: 'Overpass', sans-serif; }}

/* Ton escapade : la journée dessinée comme un plan de ligne. */
.journee {{ background: white; border: 1px solid {FILET}; padding: 1rem 1.2rem 0.6rem 0.4rem; margin-bottom: 1.5rem; }}
.journee .arret {{ grid-template-columns: 4.6rem 1.4rem 1fr; min-height: 2.6rem; }}
.journee .arret .duree {{ font-size: 1.25rem; }}
.arret.debut .troncon::before {{ top: 0.7rem; }}
.arret.fin .troncon::before {{ bottom: auto; height: 0.7rem; }}
.arret.a-pied .troncon::before {{ width: 3px; background: repeating-linear-gradient(to bottom, {GRIS} 0 4px,
                                  transparent 4px 9px); }}
.arret.a-pied .troncon::after {{ display: none; }}
.arret.a-pied .nom {{ font-family: 'Overpass', sans-serif; }}
.visite {{ color: {ENCRE}; font-size: 0.92rem; padding: 0.1rem 0 0.1rem 0.5rem; }}
.visite em {{ color: {GRIS}; font-style: normal; font-size: 0.85rem; }}
</style>
""", unsafe_allow_html=True)
