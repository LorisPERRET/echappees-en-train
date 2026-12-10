"""Échappées en train — application Streamlit.

Lancer : .venv/bin/streamlit run app/app.py

Deux pages : « Où partir ? » (explorer.py) et « Analyses » (analyses.py).
"""

import streamlit as st

from charte import style

st.set_page_config(page_title="Échappées en train", page_icon="🚆", layout="wide")
style()

# Streamlit oublie la valeur d'un champ qui n'est pas affiché : on la garde quand on change de page.
for cle in ("depart", "jour", "heure", "duree", "themes", "dest"):
    if cle in st.session_state:
        st.session_state[cle] = st.session_state[cle]

st.navigation([st.Page("explorer.py", title="Où partir ?", default=True),
               st.Page("analyses.py", title="Analyses")], position="top").run()
