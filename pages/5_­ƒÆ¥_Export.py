import os

import geopandas as gpd
import streamlit as st

from config import CONFIG
from cartographie import produire_carte_finale
from reporting import (
    generer_rapport_excel,
    exporter_donnees_powerbi,
    sauvegarder_journal_orphelins,
    sauvegarder_jointure_excel,
    sauvegarder_croisement_excel,
)
from decisions_apply import appliquer_decisions_geo
from style import configurer_page, entete, titre_section, badge, COULEURS

configurer_page("Export", "💾")
entete("💾", "Export des fichiers finaux",
       "Régénérez les livrables à partir de l'état courant des données et téléchargez-les.")

if st.session_state.get("pipeline_results") is None:
    st.warning("Aucune donnée chargée. Rendez-vous d'abord dans **📂 Import & Pipeline**.")
    st.stop()

r = st.session_state.pipeline_results
params = st.session_state.get("pipeline_params", {})

gdf_clean, gdf_removed, nb_maj = appliquer_decisions_geo(r["gdf_clean"], r["gdf_removed"])
if nb_maj:
    st.info(f"ℹ️ Les exports intègrent {nb_maj} déplacement(s) issu(s) des décisions manuelles.")

output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output")
os.makedirs(output_dir, exist_ok=True)

with st.container(border=True):
    st.markdown(
        "Cliquez sur **Générer les fichiers** pour reconstruire tous les livrables à partir "
        "de l'état courant des données (pipeline + décisions manuelles)."
    )
    if st.button("⚙️ Générer les fichiers", type="primary", width="stretch"):
        with st.spinner("Génération en cours..."):
            try:
                generer_rapport_excel(
                    r["df_prod"], r["gdf_geo"], r["anomalies"], r["df_synth_finale"],
                    r["df_anom_coop"], tous_les_journaux=r["tous_les_journaux"],
                    output_path=os.path.join(output_dir, CONFIG["output_rapport"]),
                )
                geojson_path = os.path.join(output_dir, CONFIG["output_geojson_clean"])
                gdf_clean.to_file(geojson_path, driver="GeoJSON")

                foret_gdf = r.get("foret_gdf")
                if foret_gdf is None and params.get("foret_path") and os.path.exists(params["foret_path"]):
                    try:
                        foret_gdf = gpd.read_file(params["foret_path"])
                    except Exception:
                        foret_gdf = None

                exporter_donnees_powerbi(
                    df_prod=r["df_prod"], df_plant=r["df_plant"],
                    gdf_clean=gdf_clean, gdf_removed=gdf_removed, foret_gdf=foret_gdf,
                    anomalies_dict=r["anomalies"], resultats_croisement=r["resultats_croisement"],
                    output_dir=output_dir,
                )
                sauvegarder_journal_orphelins(r["resultats_croisement"], r["resultats_jointure"], output_dir)
                sauvegarder_jointure_excel(r["df_jointure"], r["resultats_jointure"], output_dir)
                sauvegarder_croisement_excel(r["resultats_croisement"], output_dir)

                produire_carte_finale(
                    gdf_clean, gdf_removed, foret_path=params.get("foret_path"),
                    output_path=os.path.join(output_dir, CONFIG["output_map"]),
                )
                st.session_state["export_pret"] = True
                st.success("✅ Tous les fichiers ont été générés.")
            except Exception as e:
                st.error("Erreur pendant la génération des fichiers.")
                st.exception(e)

st.write("")
titre_section("📁", "Fichiers disponibles")

fichiers = [
    ("📄", "Rapport principal", CONFIG["output_rapport"],
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("🗺️", "GeoJSON nettoyé", CONFIG["output_geojson_clean"], "application/geo+json"),
    ("📊", "Export Power BI", CONFIG["output_powerbi"],
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("🔗", "Journal orphelins", CONFIG["output_journal_orphelins"],
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("🔗", "Jointure Excel complète", CONFIG["output_jointure_excel"],
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("🔗", "Croisement producteur/parcelle", CONFIG["output_croisement"],
     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
    ("🗺️", "Carte HTML", CONFIG["output_map"], "text/html"),
]

cols = st.columns(3)
for i, (icone, label, nom_fichier, mime) in enumerate(fichiers):
    chemin = os.path.join(output_dir, nom_fichier)
    existe = os.path.exists(chemin)
    with cols[i % 3]:
        with st.container(border=True):
            st.markdown(f"##### {icone} {label}")
            st.caption(f"`{nom_fichier}`")
            if existe:
                st.markdown(badge("✅ Généré", "succes"), unsafe_allow_html=True)
                with open(chemin, "rb") as f:
                    st.download_button("⬇️ Télécharger", f.read(), file_name=nom_fichier,
                                        mime=mime, key=f"dl_{nom_fichier}", width="stretch")
            else:
                st.markdown(badge("⏳ Non généré", "neutre"), unsafe_allow_html=True)
        st.write("")
