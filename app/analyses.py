"""Page « Analyses » : les résultats du livrable 3, à explorer (appelée par app.py)."""

from __future__ import annotations

import math

import altair as alt
import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

import requetes as rq
from charte import AFFICHES, ENCRE, FILET, GRIS, LIBELLE_PROFIL, RAIL

NEUTRE = "#7C8A99"
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
MOIS_LONGS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
              "novembre", "décembre"]
POLICE = "Atkinson Hyperlegible"


@st.cache_resource(ttl="1d")
def con():
    return rq.connexion()


@st.cache_data(ttl="1d")
def donnees():
    return rq.frequentation(con()), rq.composition_profils(con()), rq.regularite_ter(con())


def tracer(graphique, hauteur: int) -> None:
    st.altair_chart(graphique.properties(height=hauteur).configure(font=POLICE, background="transparent")
                    .configure_view(strokeWidth=0)
                    .configure_axis(labelColor=GRIS, titleColor=GRIS, gridColor="#E3E9EF", domainColor=FILET,
                                    tickColor=FILET, labelFontSize=12, titleFontSize=12, titleFontWeight="normal")
                    .configure_legend(labelColor=ENCRE, labelFontSize=12, titleColor=GRIS),
                    width="stretch", theme=None)


F, COMPO, REG = donnees()
st.markdown("# Ce que disent les données")
st.markdown("<p class='sous-titre'>327 gares d'Auvergne-Rhône-Alpes, leurs lieux à visiter, leurs voyageurs "
            "et la ponctualité des trains.</p>", unsafe_allow_html=True)
if F.empty:
    st.info("Les analyses ne sont pas dans cette base. Lance les scripts du dossier « analysis », puis "
            "« python etl/profils.py ».")
    st.stop()

# --------------------------------------------------------------------------- profils
st.markdown("<hr class='section'>", unsafe_allow_html=True)
st.markdown("## Huit profils de gares")
st.markdown("Les gares sont regroupées selon ce qu'on trouve à moins de 5 km : c'est ce qui donne leur couleur "
            "aux affiches.")
noms = [p for p in AFFICHES if p in set(F.profil)]
profil = st.pills("Profil à montrer", noms, default=noms[0], required=True,
                  format_func=lambda p: LIBELLE_PROFIL.get(p, p), key="profil_gare")
couleur = AFFICHES[profil][0] if profil != "Offre limitée" else ENCRE  # son gris se confondrait avec les autres
G = F[F.profil == profil]
col_carte, col_compo = st.columns([3, 2], gap="large")
with col_carte:
    carte = folium.Map(tiles="OpenStreetMap", control_scale=True)
    for r in F.sort_values("profil", key=lambda s: s == profil).itertuples():
        dedans = r.profil == profil
        folium.CircleMarker([r.lat, r.lon], radius=7 if dedans else 3.5, weight=1, color="white", fill=True,
                            fill_color=couleur if dedans else NEUTRE, fill_opacity=1,
                            tooltip=f"{r.nom} : {r.profil}").add_to(carte)
    carte.fit_bounds([[F.lat.min(), F.lon.min()], [F.lat.max(), F.lon.max()]])
    st_folium(carte, height=430, use_container_width=True, returned_objects=[], key=f"profils-{profil}")
    st.caption(f"En couleur : les {len(G)} gares du profil « {LIBELLE_PROFIL.get(profil, profil)} ». En gris : les autres.")
with col_compo:
    st.markdown("**Ce qu'on trouve autour de ces gares**")
    moi = COMPO[COMPO.profil == profil]
    tous = COMPO[COMPO.profil == "Toutes les gares"]
    ordre = moi.sort_values("part", ascending=False).theme.tolist()
    axe_y = alt.Y("theme:N", sort=ordre, title=None, axis=alt.Axis(ticks=False, domain=False, labelLimit=180))
    axe_x = alt.X("part:Q", title="Part des lieux à moins de 5 km", axis=alt.Axis(format=".0%", tickCount=4))
    infos = [alt.Tooltip("theme:N", title="Thème"), alt.Tooltip("part:Q", title="Part moyenne", format=".0%")]
    barres = alt.Chart(moi).mark_bar(color=couleur, size=16, cornerRadiusEnd=4).encode(x=axe_x, y=axe_y, tooltip=infos)
    reperes = alt.Chart(tous).mark_tick(color=RAIL, thickness=3, size=24).encode(
        x="part:Q", y=axe_y, tooltip=[alt.Tooltip("theme:N", title="Thème"),
                                      alt.Tooltip("part:Q", title="Toutes les gares", format=".0%")])
    tracer(barres + reperes, 330)
    st.caption("Trait jaune : la moyenne de toutes les gares.")

# --------------------------------------------------------------------------- pépites
st.markdown("<hr class='section'>", unsafe_allow_html=True)
st.markdown("## Les gares qui mériteraient plus de monde")
st.markdown("Un modèle estime combien de voyageurs on attend dans une gare selon ses trains et ce qu'il y a autour. "
            "Sous la diagonale, la gare reçoit moins de monde que prévu. Les points jaunes sont ceux que "
            "l'application signale « À découvrir ».")

def etiquetables(d: pd.DataFrame) -> set[str]:
    """Pépites dont le nom peut s'écrire sans chevaucher celui d'une autre ; les autres se lisent au survol."""
    gardees: list[tuple[float, float, str]] = []
    for r in d.sort_values("voyageurs_2025").itertuples():
        x, y = math.log10(r.voyageurs_prevus), math.log10(r.voyageurs_2025)
        if all(abs(x - a) > 1.8 or abs(y - b) > 0.3 for a, b, _ in gardees):
            gardees.append((x, y, r.uic))
    return {u for *_, u in gardees}


V = F[F.voyageurs_2025 > 0].assign(Gare=lambda d: d.pepite.map({True: "À découvrir", False: "Autre gare"}),
                                   court=lambda d: d.nom.str.split(" - ").str[0])
bornes = [10, 60_000_000]
echelle = alt.Scale(type="log", domain=bornes)
axe = alt.Axis(values=[10 ** k for k in range(1, 8)],
               labelExpr="datum.value >= 1e6 ? datum.value/1e6 + ' M' : datum.value >= 1e3 ? "
                         "datum.value/1e3 + ' 000' : datum.value")
base = alt.Chart(V).encode(
    x=alt.X("voyageurs_prevus:Q", scale=echelle, axis=axe, title="Voyageurs attendus par le modèle"),
    y=alt.Y("voyageurs_2025:Q", scale=echelle, axis=axe, title="Voyageurs en 2025"))
infos = [alt.Tooltip("nom:N", title="Gare"), alt.Tooltip("profil:N", title="Profil"),
         alt.Tooltip("voyageurs_2025:Q", title="Voyageurs 2025", format=",d"),
         alt.Tooltip("voyageurs_prevus:Q", title="Attendus", format=",d"),
         alt.Tooltip("lieux_a_pied:Q", title="Lieux à pied")]
diagonale = alt.Chart(pd.DataFrame({"x": bornes, "y": bornes})).mark_line(color=GRIS, strokeWidth=1).encode(
    x=alt.X("x:Q", scale=echelle), y=alt.Y("y:Q", scale=echelle))
autres = base.transform_filter("!datum.pepite").mark_circle(size=55, color="#6FA8DC", opacity=.6).encode(tooltip=infos)
pepites = base.transform_filter("datum.pepite").mark_circle(size=130, color=RAIL, opacity=1, stroke=ENCRE,
                                                            strokeWidth=1.2).encode(tooltip=infos)
etiq = base.transform_filter(alt.FieldOneOfPredicate("uic", sorted(etiquetables(V[V.pepite])))).mark_text(align="left", dx=9, dy=4, color=ENCRE, fontSize=12).encode(
    text="court:N")
col_nuage, col_table = st.columns([3, 2], gap="large")
with col_nuage:
    tracer(diagonale + autres + pepites + etiq, 470)
    st.caption("Échelles logarithmiques : chaque graduation vaut dix fois la précédente. Le modèle se trompe "
               "couramment d'un facteur 2 à 3 : c'est une piste, pas une mesure.")
with col_table:
    st.dataframe(V[V.pepite].sort_values("voyageurs_2025", ascending=False)[
        ["nom", "voyageurs_2025", "voyageurs_prevus", "lieux_a_pied"]], hide_index=True, width="stretch", height=390,
        column_config={"nom": "Gare", "lieux_a_pied": st.column_config.NumberColumn("Lieux à pied"),
                       "voyageurs_2025": st.column_config.NumberColumn("En 2025", format="localized"),
                       "voyageurs_prevus": st.column_config.NumberColumn("Attendus", format="localized")})

# --------------------------------------------------------------------------- ponctualité
st.markdown("<hr class='section'>", unsafe_allow_html=True)
st.markdown("## Les TER arrivent-ils à l'heure ?")
REG = REG.assign(mois=pd.to_datetime(REG.mois))
moyenne = REG[REG.mois.dt.year != 2020].groupby(REG.mois.dt.month).a_l_heure.median()
st.markdown(f"Sur l'ensemble de la région, {REG.a_l_heure.mean():.0f} TER sur 100 arrivent à l'heure. "
            f"{MOIS_LONGS[moyenne.idxmax() - 1].capitalize()} est le meilleur mois, {MOIS_LONGS[moyenne.idxmin() - 1]} le moins bon.")
annees = alt.Chart(REG).encode(x=alt.X("mois:T", title=None, axis=alt.Axis(format="%Y", tickCount="year")),
                               y=alt.Y("a_l_heure:Q", title="TER à l'heure (%)",
                                       scale=alt.Scale(domain=[80, 100], clamp=True)))
survol = alt.selection_point(on="pointerover", nearest=True, fields=["mois"], empty=False)
infos = [alt.Tooltip("mois:T", title="Mois", format="%m/%Y"), alt.Tooltip("a_l_heure:Q", title="À l'heure (%)", format=".1f"),
         alt.Tooltip("trains:Q", title="Trains", format=",d")]
ligne = annees.mark_line(color="#0B4F8A", strokeWidth=2)
point = annees.mark_circle(size=90, color="#0B4F8A").encode(
    opacity=alt.condition(survol, alt.value(1), alt.value(0)), tooltip=infos).add_params(survol)
col_serie, col_mois = st.columns([3, 2], gap="large")
with col_serie:
    st.markdown("**Mois par mois depuis 2013**")
    tracer(ligne + point, 300)
with col_mois:
    st.markdown("**Selon le mois de l'année**")
    M = pd.DataFrame({"mois": MOIS, "a_l_heure": [moyenne.get(k) for k in range(1, 13)]})
    tracer(alt.Chart(M).mark_circle(size=110, color="#0B4F8A", opacity=1).encode(
        x=alt.X("mois:N", sort=MOIS, title=None, axis=alt.Axis(labelAngle=0, labelOverlap=False, grid=False)),
        y=alt.Y("a_l_heure:Q", title="TER à l'heure (%)", scale=alt.Scale(domain=[85, 93])),
        tooltip=[alt.Tooltip("mois:N", title="Mois"),
                 alt.Tooltip("a_l_heure:Q", title="À l'heure (%)", format=".1f")]), 300)
st.caption("Médiane par mois, hors 2020. Les axes ne partent pas de zéro. SNCF ne publie ce chiffre que pour la "
           "région entière : il ne dit rien d'une ligne ou d'un train précis.")
