import os

import streamlit as st
from streamlit_folium import st_folium

from cartographie import produire_carte_finale
from decisions_apply import appliquer_decisions_geo
from style import configurer_page, entete, ligne_kpi, titre_section, COULEURS, squelette

configurer_page("Carte", "🗺️")
entete("🗺️", "Carte interactive",
       "Forêts classées, intersections, proximité et statut des parcelles.")

if st.session_state.get("pipeline_results") is None:
    st.warning("Aucune donnée chargée. Rendez-vous d'abord dans **📂 Import & Pipeline**.")
    st.stop()

r = st.session_state.pipeline_results
params = st.session_state.get("pipeline_params", {})

gdf_clean, gdf_removed, nb_maj = appliquer_decisions_geo(r["gdf_clean"], r["gdf_removed"])
if nb_maj:
    st.info(f"ℹ️ {nb_maj} parcelle(s) déplacée(s) suite aux décisions manuelles enregistrées.")

titre_section("⚙️", "Paramètres d'affichage")
with st.container(border=True):
    seuil_proximite = st.slider(
        "🌲 Seuil de proximité aux forêts (mètres)", min_value=100, max_value=5000,
        value=1000, step=100,
        help="Distance en dessous de laquelle une parcelle est considérée « proche » "
             "d'une forêt classée.",
    )

nb_intersect = int((gdf_clean.get("intersection_foret", 0) == True).sum()) if "intersection_foret" in gdf_clean.columns else 0
nb_proche = int((gdf_clean.get("distance_foret_m", 0) < seuil_proximite).sum()) if "distance_foret_m" in gdf_clean.columns else 0

ligne_kpi([
    {"label": "Parcelles valides", "valeur": len(gdf_clean), "icone": "✅", "couleur": COULEURS["succes"]},
    {"label": "Parcelles supprimées", "valeur": len(gdf_removed), "icone": "🗑️", "couleur": COULEURS["danger"]},
    {"label": "Intersectent une forêt", "valeur": nb_intersect, "icone": "🌲", "couleur": COULEURS["danger"]},
    {"label": f"Proches (< {seuil_proximite} m)", "valeur": nb_proche, "icone": "📍", "couleur": COULEURS["attention"]},
])
st.write("")

squelette_carte = squelette(nb_lignes=1, hauteurs=(650,))
output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, "carte_finale.html")
try:
    m = produire_carte_finale(
        gdf_clean, gdf_removed,
        foret_path=params.get("foret_path"),
        output_path=output_path,
        seuil_proximite=seuil_proximite,
    )
except Exception as e:
    squelette_carte.empty()
    st.error("Erreur lors de la génération de la carte.")
    st.exception(e)
    st.stop()
squelette_carte.empty()

with st.container(border=True):
    st_folium(m, width=1200, height=650, returned_objects=[])

st.write("")
st.download_button(
    "⬇️ Télécharger la carte (HTML autonome)",
    data=open(output_path, "rb").read(),
    file_name="carte_finale.html",
    mime="text/html",
)
