"""Échappées en train — application Streamlit.

Lancer : .venv/bin/streamlit run app/app.py

Parcours (Miro, story map) : choisir son départ → explorer où aller → comparer → découvrir les visites
→ préparer son escapade.
"""

from __future__ import annotations

import datetime as dt
import html
import math

import folium
import streamlit as st
import streamlit.components.v1 as components
from streamlit_folium import st_folium

import requetes as rq

st.set_page_config(page_title="Échappées en train", page_icon="🚆", layout="wide")

# --------------------------------------------------------------------------- style
ENCRE, PAPIER, FILET, RAIL, GRIS = "#17324D", "#F7F9FB", "#D3DCE5", "#F2B705", "#5A6B7D"
# Durée de trajet → bleu de plus en plus clair (carte et schéma de ligne).
PALIERS = [(60, "Moins d'1 h", "#0B4F8A"), (120, "Entre 1 h et 2 h", "#2E7BC4"),
           (180, "Entre 2 h et 3 h", "#6FA8DC"), (10_000, "Plus de 3 h", "#A9C8E8")]
COULEURS_THEMES = {
    "Musées & expositions": "#6B4C9A", "Patrimoine": "#8A5A2B", "Nature & panoramas": "#2F7D4F",
    "Randonnées & balades": "#6E8B1E", "Activités & loisirs": "#1F6FB2", "Terroir & savoir-faire": "#9B2F4E",
    "Événements": "#C77700", "Restauration": "#5A6B7D", "Hébergement": "#5A6B7D",
    "Services & équipements": "#5A6B7D",
}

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
.affiche {{ border-radius: 4px; overflow: hidden; background: var(--fond); color: white; height: 19rem;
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
               line-height: 0.92; margin: 0; padding: 0; color: white; overflow: hidden; display: -webkit-box;
               -webkit-line-clamp: 2; -webkit-box-orient: vertical; }}
.affiche .profil {{ font-size: 0.8rem; opacity: 0.88; margin-top: 0.2rem; }}
.affiche .info {{ margin-top: auto; display: flex; justify-content: space-between; font-size: 0.85rem; }}
.affiche .info b {{ font-family: 'Overpass', sans-serif; font-size: 0.98rem; }}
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


# --------------------------------------------------------------------------- données
@st.cache_resource(ttl="1d")
def con():
    return rq.connexion()


@st.cache_data(ttl="1d")
def gares():
    return rq.gares_aura(con())


@st.cache_data(ttl="1d")
def destinations(uic, jour, heure, duree_max, themes):
    return rq.destinations(con(), uic, jour, heure, duree_max, themes)


@st.cache_data(ttl="1d")
def trains(o, d, jour, heure):
    return rq.trains(con(), o, d, jour, heure)


@st.cache_data(ttl="1d")
def lieux(uic, jour, themes):
    return rq.lieux_autour(con(), uic, jour, themes=themes)


@st.cache_data(ttl="1d")
def profils():
    return rq.profils(con())


@st.cache_data(ttl="1d")
def photos():
    return rq.photos(con())


@st.cache_data(ttl="1d")
def sources():
    return rq.sources(con())


def duree_txt(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return f"{m} min" if h == 0 else f"{h} h {m:02d}" if m else f"{h} h"


def distance_txt(m: int) -> str:
    return f"{m} m" if m < 1000 else f"{m / 1000:.1f} km".replace(".", ",")


def palier(minutes: int) -> tuple[str, str]:
    for borne, libelle, couleur in PALIERS:
        if minutes < borne:
            return libelle, couleur
    return PALIERS[-1][1:]


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
        "octobre", "novembre", "décembre"]


def date_txt(d: dt.date) -> str:
    return f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]}"


# --------------------------------------------------------------------------- affiches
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


def paysage(profil: str, graine: int) -> str:
    """SVG du paysage d'une affiche ; `graine` décale le soleil d'une gare à l'autre."""
    f, c, motif = AFFICHES.get(profil, AFFICHES["Offre limitée"])
    s = (f"<svg viewBox='0 0 300 170' preserveAspectRatio='xMidYMid slice' aria-hidden='true'>"
         f"<rect width='300' height='170' fill='{c}'/>"
         f"<circle cx='{220 - graine % 120}' cy='52' r='24' fill='#fff' opacity='.75'/>"
         # Une gare sur deux voit son paysage en miroir : deux affiches voisines du même profil diffèrent.
         + ("<g transform='translate(300 0) scale(-1 1)'>" if graine % 2 else "<g>"))
    if motif == "montagne":
        s += (f"<path d='M0 170 L70 60 L115 120 L170 40 L250 150 L300 110 L300 170Z' fill='{f}'/>"
              "<path d='M170 40 L188 66 L176 62 L164 70 L156 60Z M70 60 L84 82 L72 78 L62 84Z' fill='#fff'/>"
              "<rect y='150' width='300' height='20' fill='#7FB3CF'/>")
    elif motif == "collines":
        s += (f"<path d='M0 120 Q80 70 160 115 T300 100 L300 170 L0 170Z' fill='{f}' opacity='.55'/>"
              f"<path d='M0 150 Q90 105 190 140 T300 135 L300 170 L0 170Z' fill='{f}'/>")
    elif motif == "toits":
        s += (f"<path d='M0 170 L0 110 L30 90 L60 110 L60 170Z M60 170 L60 100 L80 100 L80 70 L95 40 L110 70 "
              f"L110 100 L140 100 L140 170Z M140 170 L140 115 L175 85 L210 115 L210 170Z M210 170 L210 95 "
              f"L255 95 L255 170Z M255 170 L255 120 L280 100 L300 120 L300 170Z' fill='{f}'/>"
              f"<rect x='225' y='108' width='10' height='14' fill='{c}'/>"
              f"<rect x='160' y='125' width='10' height='16' fill='{c}'/>")
    elif motif == "ville":
        s += (f"<path d='M0 170 L0 120 L25 120 L25 95 L50 95 L50 130 L70 130 L70 70 L95 70 L95 130 L115 130 "
              f"L115 100 Q140 60 165 100 L165 130 L185 130 L185 85 L210 85 L210 125 L240 125 L240 105 L265 105 "
              f"L265 135 L300 135 L300 170Z' fill='{f}'/>")
    elif motif == "fanions":
        s += (f"<path d='M0 140 Q150 100 300 140 L300 170 L0 170Z' fill='{f}'/>"
              f"<path d='M10 30 Q150 75 290 30' stroke='{f}' fill='none' stroke-width='2'/>")
        for k in range(9):
            x, y = 25 + k * 30, 30 + math.sin(k / 8 * math.pi) * 22
            s += f"<path d='M{x - 9} {y:.0f} L{x + 9} {y:.0f} L{x} {y + 18:.0f}Z' fill='{(RAIL, f, '#fff')[k % 3]}'/>"
    elif motif == "arbres":
        s += f"<path d='M0 140 Q150 115 300 140 L300 170 L0 170Z' fill='{f}'/>"
        for k, x in enumerate((40, 95, 150, 215, 265)):
            s += (f"<rect x='{x - 3}' y='{100 + k % 2 * 8}' width='6' height='36' fill='{f}'/>"
                  f"<circle cx='{x}' cy='{95 + k % 2 * 8}' r='{20 + k % 3 * 4}' fill='{f}'/>")
    elif motif == "vignes":
        s += f"<path d='M0 100 Q150 70 300 95 L300 170 L0 170Z' fill='{f}' opacity='.35'/>"
        for k in range(7):
            s += (f"<path d='M{-20 + k * 50} 170 Q{40 + k * 30} 120 {150 + k * 12} 100' stroke='{f}' "
                  f"stroke-width='7' fill='none' stroke-dasharray='2 9' stroke-linecap='round'/>")
    return s + "</g></svg>"


def credit(r) -> str:
    return f"Photo {html.escape(r.auteur)}, {html.escape(r.licence)}" if isinstance(r.auteur, str) \
        else f"Photo, {html.escape(r.licence)}"


def visuel(r) -> str:
    """La photo de la commune (Wikimedia Commons) si on en a une, sinon le paysage dessiné du profil."""
    if not isinstance(r.image_url, str):
        return paysage(r.profil, int(r.uic))
    return (f"<div class='photo'><img src='{html.escape(r.image_url)}' alt='' loading='lazy'>"
            f"<span class='credit'>{credit(r)}</span></div>")


def affiche(r, choisie: bool) -> str:
    fond = AFFICHES.get(r.profil, AFFICHES["Offre limitée"])[0]
    lieux_txt = f"lieu{'x' * int(r.visites_a_pied > 1)} à pied"
    return (f"<div class='affiche{' choisie' * choisie}' style='--fond:{fond}'>{visuel(r)}"
            + ("<span class='decouvrir'>À découvrir</span>" if r.pepite else "")
            + f"<div class='bas'><div class='titre'>{html.escape(r.nom.split(' - ')[0])}</div>"
            f"<div class='profil'>{html.escape(LIBELLE_PROFIL.get(r.profil, r.profil))}</div>"
            f"<div class='info'><span><b>{duree_txt(r.duree_min)}</b> de train</span>"
            f"<span><b>{r.visites_a_pied}</b> {lieux_txt}</span></div></div></div>")


def choisir(uic: str) -> None:
    st.session_state.dest = uic
    st.session_state.defiler = True


# --------------------------------------------------------------------------- départ (barre latérale)
G = gares()
debut, fin = rq.periode_couverte(con())
aujourd_hui = max(dt.date.today(), debut)
samedi = aujourd_hui + dt.timedelta(days=(5 - aujourd_hui.weekday()) % 7)

with st.sidebar:
    st.markdown("<div class='marque'>Échappées en train<small>Sorties à la journée en Auvergne-Rhône-Alpes"
                "</small></div>", unsafe_allow_html=True)
    st.markdown("## Ton départ")
    noms = dict(zip(G.uic, G.nom))
    defaut = list(G.uic).index("87723197") if "87723197" in noms else 0
    uic_o = st.selectbox("Gare de départ", G.uic, index=defaut, format_func=noms.get,
                         help="Gares d'Auvergne-Rhône-Alpes desservies par au moins un train.")
    jour = st.date_input("Jour de la sortie", value=min(samedi, fin), min_value=aujourd_hui, max_value=fin,
                         format="DD/MM/YYYY",
                         help=f"Horaires SNCF disponibles jusqu'au {fin:%d/%m/%Y}.")
    heure = st.time_input("Partir à partir de", value=dt.time(8, 0), step=dt.timedelta(minutes=15))
    duree_lib = st.select_slider("Temps de train maximum",
                                 options=["1 h", "1 h 30", "2 h", "2 h 30", "3 h", "Pas de limite"], value="2 h")
    duree_max = {"1 h": 60, "1 h 30": 90, "2 h": 120, "2 h 30": 150, "3 h": 180}.get(duree_lib)
    themes = st.pills("Ce qui te tente", rq.THEMES_VISITE, selection_mode="multi",
                      default=list(rq.THEMES_VISITE))
    themes = tuple(themes) or rq.THEMES_VISITE
    st.caption("Uniquement des trains directs, départ et arrivée en Auvergne-Rhône-Alpes, "
               "à plus de 10 km de ta gare.")

heure_min = heure.hour * 60 + heure.minute
D = destinations(uic_o, jour, heure_min, duree_max, themes)
D = (D.merge(profils(), on="uic", how="left").fillna({"profil": "Offre limitée", "pepite": False})
     .merge(photos(), on="uic", how="left"))

# --------------------------------------------------------------------------- explorer où aller
st.markdown(f"# Où partir depuis {noms[uic_o]}\u00a0?")
st.markdown(f"<p class='sous-titre'>Le {date_txt(jour)}, en partant après <span class='h'>{heure:%H:%M}</span>, en train direct"
            + (f" et en moins de {duree_lib} de trajet." if duree_max else ".") + "</p>", unsafe_allow_html=True)

if D.empty:
    tous = destinations(uic_o, jour, 0, None, themes)
    if tous.empty:
        st.warning(f"Aucun train ne part de {noms[uic_o]} le {date_txt(jour)}. Choisis un autre jour.")
    else:
        st.warning("Aucune destination ne correspond à ces critères. Pars plus tôt ou allonge le temps de train : "
                   f"{len(tous)} destinations sont possibles ce jour-là.")
    st.stop()

if "dest" not in st.session_state or st.session_state.dest not in set(D.uic):
    st.session_state.dest = D.sort_values(["visites_a_pied", "duree_min"], ascending=[False, True]).uic.iloc[0]

col_vue, col_tri = st.columns([1, 2], vertical_alignment="bottom")
with col_vue:
    vue = st.segmented_control("Affichage", ["Affiches", "Carte"], default="Affiches", key="vue",
                               label_visibility="collapsed") or "Affiches"

if vue == "Affiches":
    with col_tri:
        tri = st.segmented_control("Trier", ["Le plus à voir", "Le plus rapide", "À découvrir"],
                                   default="Le plus à voir", key="tri", label_visibility="collapsed") \
              or "Le plus à voir"
    cles = {"Le plus à voir": (["visites_a_pied", "duree_min"], [False, True]),
            "Le plus rapide": (["duree_min", "visites_a_pied"], [True, False]),
            "À découvrir": (["pepite", "visites_a_pied"], [False, False])}[tri]
    Dt = D.sort_values(cles[0], ascending=cles[1])
    nb = len(Dt) if st.session_state.get("tout_voir") else min(8, len(Dt))
    for debut_rangee in range(0, nb, 4):
        for col, r in zip(st.columns(4, gap="medium"), Dt.iloc[debut_rangee:debut_rangee + 4].itertuples()):
            with col, st.container(key=f"affiche_{r.uic}"):
                st.markdown(affiche(r, r.uic == st.session_state.dest), unsafe_allow_html=True)
                st.button(f"Ouvrir {r.nom}", key=f"ouvrir_{r.uic}", on_click=choisir, args=(r.uic,))
    if nb < len(Dt):
        st.button(f"Voir les {len(Dt) - nb} autres destinations", on_click=st.session_state.update,
                  kwargs={"tout_voir": True})
    st.caption("Le paysage de chaque affiche dépend du profil touristique de la gare. « À découvrir » : "
               "une gare peu fréquentée au regard de tout ce qu'il y a à voir autour.")
else:
    col_carte, col_ligne = st.columns([3, 2], gap="large")

    with col_carte:
        o = G[G.uic == uic_o].iloc[0]
        carte = folium.Map(location=[o.lat, o.lon], zoom_start=8, tiles="OpenStreetMap", control_scale=True)
        folium.Marker([o.lat, o.lon], tooltip=f"Départ : {o.nom}",
                      icon=folium.Icon(color="darkblue", icon="train", prefix="fa")).add_to(carte)
        for r in D.itertuples():
            choisi = r.uic == st.session_state.dest
            folium.CircleMarker(
                [r.lat, r.lon], radius=6 + min(r.visites_a_pied, 200) ** 0.5,
                color=ENCRE if choisi else "white", weight=3 if choisi else 1,
                fill=True, fill_color=RAIL if choisi else palier(r.duree_min)[1], fill_opacity=0.95,
                tooltip=f"{r.nom} : {duree_txt(r.duree_min)}, {r.visites_a_pied} visites à pied",
            ).add_to(carte)
        carte.fit_bounds([[min(D.lat.min(), o.lat), min(D.lon.min(), o.lon)],
                          [max(D.lat.max(), o.lat), max(D.lon.max(), o.lon)]], padding=(20, 20))
        clic = st_folium(carte, height=520, use_container_width=True, returned_objects=["last_object_clicked"],
                         key=f"carte-{uic_o}")
        st.caption("Plus le cercle est grand, plus il y a de choses à visiter à pied depuis la gare. "
                   "Clique sur une gare pour l'ouvrir.")

        point = (clic or {}).get("last_object_clicked")
        if point and point != st.session_state.get("dernier_clic"):
            st.session_state.dernier_clic = point
            proche = ((D.lat - point["lat"]) ** 2 + (D.lon - point["lng"]) ** 2).idxmin()
            if D.loc[proche, "uic"] != st.session_state.dest:
                st.session_state.dest = D.loc[proche, "uic"]
                st.rerun()

    with col_ligne:
        st.markdown(f"**{len(D)} destinations**, de la plus proche à la plus lointaine")
        lignes, palier_courant = ["<div class='ligne'>"], None
        for r in D.itertuples():
            libelle, couleur = palier(r.duree_min)
            if libelle != palier_courant:
                lignes.append(f"<div class='palier'>{libelle}</div>")
                palier_courant = libelle
            evts = f", dont {r.evenements_jour} événement{'s' * (r.evenements_jour > 1)} ce jour-là" if r.evenements_jour else ""
            detail = (f"Arrivée {r.arrivee}, {r.trains_jour} train{'s' * (r.trains_jour > 1)} direct"
                      f"{'s' * (r.trains_jour > 1)}. {r.visites_a_pied} visites à pied{evts}.")
            classe = "arret choisi" if r.uic == st.session_state.dest else "arret"
            lignes.append(f"<div class='{classe}' style='--c:{couleur}'><div class='duree'>{duree_txt(r.duree_min)}</div>"
                          f"<div class='troncon'></div><div><div class='nom'>{html.escape(r.nom)}</div>"
                          f"<div class='detail'>{detail}</div></div></div>")
        lignes.append("</div>")
        with st.container(height=520, border=False):
            st.markdown("".join(lignes), unsafe_allow_html=True)

noms_dest = dict(zip(D.uic, D.nom))
st.selectbox("Destination", D.uic, key="dest", format_func=lambda u: f"{noms_dest[u]} "
             f"({duree_txt(D.set_index('uic').loc[u, 'duree_min'])})")

# --------------------------------------------------------------------------- fiche destination
dest = D.set_index("uic").loc[st.session_state.dest]
uic_d = st.session_state.dest
st.markdown("<hr class='section'>", unsafe_allow_html=True)
evts_txt = (f", dont {dest.evenements_jour} événement{'s' * int(dest.evenements_jour > 1)} ce jour-là"
            if dest.evenements_jour else "")
badge = " <span class='decouvrir'>À découvrir</span>" if dest.pepite else ""
col_fiche, col_photo = st.columns([3, 2], gap="large") if isinstance(dest.image_url, str) else (st.container(), None)
col_fiche.markdown(f"<div class='destination' id='fiche'><h2>{html.escape(dest.nom)}</h2>"
            f"<p class='profil'>{html.escape(LIBELLE_PROFIL.get(dest.profil, dest.profil))}{badge}</p><p>À {duree_txt(dest.duree_min)} de "
            f"{html.escape(noms[uic_o])} en train direct, {dest.trains_jour} train{'s' * int(dest.trains_jour > 1)} "
            f"dans la journée. {dest.visites_a_pied} visites à pied de la gare{evts_txt}.</p></div>",
            unsafe_allow_html=True)
if col_photo is not None:
    col_photo.markdown(f"<div class='fiche-photo'><img src='{html.escape(dest.image_url)}' "
                       f"alt='{html.escape(dest.nom.split(' - ')[0])}'><p>{credit(dest)}, "
                       f"<a href='{html.escape(dest.page_url)}' target='_blank'>Wikimedia Commons</a></p></div>",
                       unsafe_allow_html=True)
if st.session_state.pop("defiler", False):
    # Après un clic sur une affiche, on amène la fiche à l'écran (sans animation si l'utilisateur l'a demandé).
    components.html("<script>const d = window.parent.document; d.getElementById('fiche')?.scrollIntoView("
                    "{behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});"
                    "</script>", height=0)


def mode_court(mode: str) -> str:
    return mode.removeprefix("Train ") if mode != "Train" else mode


def libelle_train(T, i) -> str:
    return f"**{T.depart[i]}** → {T.arrivee[i]}   {duree_txt(T.duree_min[i])}, {mode_court(T['mode'][i])}"


col_aller, col_retour = st.columns(2, gap="large")
with col_aller:
    st.markdown("### Aller")
    A = trains(uic_o, uic_d, jour, heure_min)
    choix_aller = st.radio("Train aller", A.index, format_func=lambda i: libelle_train(A, i),
                           label_visibility="collapsed")
    aller = A.loc[choix_aller]
with col_retour:
    st.markdown("### Retour")
    R = trains(uic_d, uic_o, jour, int(aller.arr_min) + 30)
    if R.empty:
        st.warning(f"Pas de train direct pour revenir à {noms[uic_o]} ce jour-là après ton arrivée. "
                   "Vérifie un retour avec correspondance avant de partir.")
        retour = None
    else:
        # Par défaut : le dernier retour qui part avant 18 h 30 (sortie à la journée).
        avant_soir = R.index[R.dep_min <= 18 * 60 + 30]
        defaut_retour = list(R.index).index(avant_soir[-1]) if len(avant_soir) else len(R) - 1
        choix_retour = st.radio("Train retour", R.index, index=defaut_retour,
                                format_func=lambda i: libelle_train(R, i), label_visibility="collapsed")
        retour = R.loc[choix_retour]
        sur_place = int(retour.dep_min - aller.arr_min)
        st.markdown(f"<div class='sur-place'><span class='horaire'>{duree_txt(sur_place)}</span> sur place "
                    f"à {html.escape(dest.nom)}</div>", unsafe_allow_html=True)

# --------------------------------------------------------------------------- visites
st.markdown("<hr class='section'>", unsafe_allow_html=True)
st.markdown(f"### Quoi visiter autour de la gare de {html.escape(dest.nom)}")
L = lieux(uic_d, jour, themes)
a_pied = st.toggle("Seulement à pied (moins de 1,5 km de la gare)", value=True)
if a_pied:
    L = L[L.distance_m <= rq.RAYON_A_PIED_M]

if L.empty:
    st.info("Aucune visite de ces thèmes autour de cette gare. Désactive « Seulement à pied » "
            "ou ajoute des thèmes dans la barre de gauche.")
    choisis = L
else:
    compte = L.theme.value_counts()
    st.markdown("<div class='etiquettes'>" + "".join(
        f"<span><span class='pastille' style='background:{COULEURS_THEMES[t]}'></span>{t} <b>{n}</b></span>"
        for t, n in compte.items()) + "</div>", unsafe_allow_html=True)
    col_liste, col_mini = st.columns([3, 2], gap="large")
    with col_liste:
        vue = L.assign(distance=L.distance_m.map(distance_txt),
                       site_web=L.site_web.fillna("")
                       )[["nom", "distance", "type_libelle", "site_web"]]
        sel = st.dataframe(
            vue, hide_index=True, width="stretch", height=420,
            on_select="rerun", selection_mode="multi-row", key=f"lieux-{uic_d}",
            column_config={
                "nom": st.column_config.TextColumn("Lieu", width="medium"),
                "distance": st.column_config.TextColumn("Distance", width="small",
                                                        help="À vol d'oiseau depuis la gare : "
                                                        "le chemin à pied est plus long."),
                "type_libelle": st.column_config.TextColumn("Type", width="medium"),
                "site_web": st.column_config.LinkColumn("Site", display_text="ouvrir", width="small"),
            })
        st.caption("Coche les lieux qui t'intéressent pour les ajouter à ton escapade.")
        choisis = L.iloc[sel.selection.rows]
    with col_mini:
        mini = folium.Map(location=[dest.lat, dest.lon], zoom_start=14 if a_pied else 12,
                          tiles="OpenStreetMap")
        folium.Marker([dest.lat, dest.lon], tooltip=f"Gare de {dest.nom}",
                      icon=folium.Icon(color="darkblue", icon="train", prefix="fa")).add_to(mini)
        folium.Circle([dest.lat, dest.lon], radius=rq.RAYON_A_PIED_M, color=RAIL, weight=2, fill=False,
                      tooltip="1,5 km à vol d'oiseau").add_to(mini)
        for r in L.itertuples():
            pris = r.id_lieu in set(choisis.id_lieu)
            folium.CircleMarker([r.lat, r.lon], radius=8 if pris else 5, color=ENCRE if pris else "white",
                                weight=2 if pris else 1, fill=True, fill_color=COULEURS_THEMES[r.theme],
                                fill_opacity=0.95, tooltip=f"{r.nom} ({r.type_libelle})").add_to(mini)
        st_folium(mini, height=420, use_container_width=True, returned_objects=[], key=f"mini-{uic_d}")

# --------------------------------------------------------------------------- escapade
st.markdown("<hr class='section'>", unsafe_allow_html=True)
st.markdown("## Ton escapade")
texte = [f"Escapade à {dest.nom}, le {date_txt(jour)}",
         f"Aller : {noms[uic_o]} {aller.depart} → {dest.nom} {aller.arrivee} ({aller['mode']}, "
         f"{duree_txt(aller.duree_min)})"]
if retour is not None:
    texte.append(f"Retour : {dest.nom} {retour.depart} → {noms[uic_o]} {retour.arrivee} ({retour['mode']}, "
                 f"{duree_txt(retour.duree_min)})")
    texte.append(f"Temps sur place : {duree_txt(sur_place)}")
else:
    texte.append("Retour : pas de train direct après l'arrivée, à vérifier avant de partir")
if len(choisis):
    texte.append("À visiter :")
    texte += [f"  - {r.nom} ({r.type_libelle}), à {distance_txt(r.distance_m)} de la gare à vol d'oiseau"
              for r in choisis.itertuples()]

def arret(heure_txt: str, nom: str, detail: str = "", classe: str = "") -> str:
    return (f"<div class='arret {classe}' style='--c:{ENCRE}'><div class='duree'>{heure_txt}</div>"
            f"<div class='troncon'></div><div><div class='nom'>{html.escape(nom)}</div>"
            f"<div class='detail'>{detail}</div></div></div>")


e = html.escape
etapes = [arret(aller.depart, noms[uic_o], f"{mode_court(aller['mode'])}, {duree_txt(aller.duree_min)} de trajet",
                "debut"),
          arret(aller.arrivee, dest.nom, "Arrivée")]
visites = "".join(f"<div class='visite'><span class='pastille' style='background:{COULEURS_THEMES[r.theme]}'>"
                  f"</span>{e(r.nom)} <em>{e(r.type_libelle)}, à {distance_txt(r.distance_m)}</em></div>"
                  for r in choisis.itertuples()) or "<div class='visite'><em>Coche des lieux plus haut pour " \
                                                    "les ajouter ici.</em></div>"
if retour is not None:
    etapes.append(f"<div class='arret a-pied'><div class='duree'></div><div class='troncon'></div><div>"
                  f"<div class='nom'>{duree_txt(sur_place)} sur place</div>{visites}<div class='detail'></div>"
                  f"</div></div>")
    etapes.append(arret(retour.depart, dest.nom, f"{mode_court(retour['mode'])}, {duree_txt(retour.duree_min)} "
                        "de trajet"))
    etapes.append(arret(retour.arrivee, noms[uic_o], "Retour", "fin"))
else:
    etapes.append(f"<div class='arret a-pied fin'><div class='duree'></div><div class='troncon'></div><div>"
                  f"<div class='nom'>Pas de retour direct</div>{visites}</div></div>")

col_res, col_act = st.columns([3, 1], gap="large")
with col_res:
    st.markdown(f"<p class='sous-titre' style='margin-top:-0.4rem'>{e(dest.nom)}, le {date_txt(jour)}</p>"
                f"<div class='journee'><div class='ligne'>{''.join(etapes)}</div></div>", unsafe_allow_html=True)
    for r in choisis.itertuples():
        if isinstance(r.description, str):
            with st.expander(r.nom):
                st.write(r.description)
                st.caption(f"{r.adresse or ''} {r.code_postal or ''} {r.commune or ''}".strip()
                           + f". Source : {r.createur}, mis à jour le {r.date_maj}.")
with col_act:
    st.download_button("Télécharger le programme", "\n".join(texte), file_name=f"escapade-{dest.nom}.txt",
                       width="stretch")
    st.link_button("Réserver sur SNCF Connect", "https://www.sncf-connect.com", width="stretch")
    st.caption("Vérifie les horaires au moment de réserver : ils peuvent changer.")

# --------------------------------------------------------------------------- sources
with st.expander("Sources et fraîcheur des données"):
    S = sources()
    for r in S.itertuples():
        st.markdown(f"- **{r.source}** : {r.producer}, licence {r.licence}, téléchargé le "
                    f"{r.downloaded_at[:10]} ([lien]({r.url}))")
    st.caption("Horaires théoriques : les travaux et les retards ne sont pas pris en compte. "
               "Distances à vol d'oiseau : le trajet à pied réel est plus long.")
