import os

import streamlit as st

from pipeline_runner import executer_pipeline
from style import configurer_page, entete, titre_section, ligne_kpi, badge, COULEURS
import persistence

configurer_page("Import & Pipeline", "📂")
entete("📂", "Import des données & exécution du pipeline",
       "Chargez vos fichiers sources, ajustez les seuils de détection, puis lancez le pipeline.")

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "output", "_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _sauver(upload, nom_fixe):
    chemin = os.path.join(UPLOAD_DIR, nom_fixe)
    with open(chemin, "wb") as f:
        f.write(upload.getbuffer())
    return chemin


# ---------------------------------------------------------------------------
# 1. Fichiers sources
# ---------------------------------------------------------------------------
titre_section("📁", "Fichiers sources")
with st.container(border=True):
    st.caption(
        "Le classeur Excel doit contenir les feuilles **`(1) Registre Producteurs`** et "
        "**`(2) Registre Plantations`**. Le GeoJSON des forêts classées est optionnel."
    )
    col1, col2, col3 = st.columns(3)
    with col1:
        fichier_excel = st.file_uploader("📊 Classeur Excel producteurs / plantations", type=["xlsx", "xls"])
    with col2:
        fichier_geojson = st.file_uploader("🗺️ GeoJSON des parcelles", type=["geojson", "json"])
    with col3:
        fichier_foret = st.file_uploader("🌲 GeoJSON des forêts classées (optionnel)", type=["geojson", "json"])

# ---------------------------------------------------------------------------
# 2. Paramètres
# ---------------------------------------------------------------------------
titre_section("⚙️", "Paramètres du pipeline")
with st.container(border=True):
    p1, p2, p3 = st.columns(3)
    with p1:
        seuil_chevauchement = st.slider(
            "Seuil de chevauchement", 0.0, 1.0, 0.15, 0.01,
            help="Fraction de surface partagée au-delà de laquelle deux parcelles sont "
                 "considérées en chevauchement.",
        )
    with p2:
        seuil_ecart_surface = st.slider(
            "Seuil d'écart de superficie (%)", 0.0, 100.0, 10.0, 1.0,
            help="Écart en % entre superficie déclarée (Excel) et superficie calculée "
                 "(GeoJSON) à partir duquel une anomalie est levée.",
        )
    with p3:
        annee_reference = st.number_input("Année de référence (âges)", min_value=2000,
                                           max_value=2100, value=2025)

fichiers_prets = bool(fichier_excel and fichier_geojson)
lancer = st.button("🚀 Lancer le pipeline", type="primary", width="stretch",
                    disabled=not fichiers_prets)

if not fichiers_prets:
    st.markdown(badge("Chargez au minimum le fichier Excel et le GeoJSON des parcelles", "attention"),
                unsafe_allow_html=True)

if lancer:
    excel_path = _sauver(fichier_excel, "excel_upload.xlsx")
    geojson_path = _sauver(fichier_geojson, "parcelles_upload.geojson")
    foret_path = _sauver(fichier_foret, "forets_upload.geojson") if fichier_foret else None

    status_box = st.status("Exécution du pipeline...", expanded=True)

    def _cb(msg):
        status_box.write(f"- {msg}")

    try:
        resultats = executer_pipeline(
            excel_path=excel_path, geojson_path=geojson_path, foret_path=foret_path,
            seuil_chevauchement=seuil_chevauchement, seuil_ecart_surface=seuil_ecart_surface,
            annee_reference=int(annee_reference), progress_callback=_cb,
        )
        st.session_state.pipeline_results = resultats
        st.session_state.pipeline_params = {
            "seuil_chevauchement": seuil_chevauchement,
            "seuil_ecart_surface": seuil_ecart_surface,
            "annee_reference": annee_reference,
            "foret_path": foret_path,
        }
        status_box.update(label="✅ Pipeline terminé avec succès", state="complete", expanded=False)
        st.success("Pipeline exécuté. Rendez-vous dans **⚠️ Anomalies** pour la revue manuelle.")
    except Exception as e:
        status_box.update(label="❌ Erreur pendant le pipeline", state="error", expanded=True)
        st.exception(e)

# ---------------------------------------------------------------------------
# 3. Résumé du dernier run
# ---------------------------------------------------------------------------
if st.session_state.get("pipeline_results") is not None:
    r = st.session_state.pipeline_results
    st.write("")
    titre_section("📋", "Résumé du dernier run")
    ligne_kpi([
        {"label": "Parcelles totales", "valeur": len(r["gdf_geo"]), "icone": "🗺️", "couleur": COULEURS["info"]},
        {"label": "Parcelles valides", "valeur": len(r["gdf_clean"]), "icone": "✅", "couleur": COULEURS["succes"]},
        {"label": "Parcelles supprimées", "valeur": len(r["gdf_removed"]), "icone": "🗑️", "couleur": COULEURS["danger"]},
        {"label": "Anomalies détectées", "valeur": len(r["df_anomalies_flat"]), "icone": "⚠️", "couleur": COULEURS["attention"]},
        {"label": "Producteurs", "valeur": len(r["df_prod"]), "icone": "👥", "couleur": COULEURS["primaire"]},
    ])

    nb_decisions = len(persistence.charger_decisions())
    if nb_decisions:
        st.info(f"ℹ️ {nb_decisions} décision(s) manuelle(s) enregistrée(s) précédemment — "
                "elles seront proposées dans l'onglet **Anomalies**.")

    with st.expander("🗑️ Réinitialiser toutes les décisions manuelles enregistrées"):
        st.warning("Action irréversible : supprime toutes les décisions manuelles de la base locale.")
        if st.button("Confirmer la réinitialisation"):
            persistence.reinitialiser_toutes_decisions()
            st.success("Décisions réinitialisées.")
            st.rerun()
