"""
app.py
Application Streamlit — Contrôle Qualité Géospatial Cacao
Point d'entrée / page d'accueil.
"""

import streamlit as st

from style import configurer_page, entete, ligne_kpi, titre_section, badge, COULEURS

configurer_page("Accueil", "🌍")

if "pipeline_results" not in st.session_state:
    st.session_state.pipeline_results = None
if "pipeline_params" not in st.session_state:
    st.session_state.pipeline_params = {}

entete(
    "🌍", "Contrôle Qualité Géospatial — Producteurs & Parcelles Cacao",
    "Revue interactive du pipeline de contrôle qualité : anomalies, cartographie et indicateurs, "
    "avec traçabilité complète des décisions manuelles.",
)

# ---------------------------------------------------------------------------
# Statut
# ---------------------------------------------------------------------------
r = st.session_state.pipeline_results
if r is None:
    st.info(
        "⏳ **Aucune donnée chargée pour l'instant.** Commencez par l'étape "
        "**📂 Import & Pipeline** dans le menu à gauche.",
        icon="⏳",
    )
else:
    ligne_kpi([
        {"label": "Parcelles valides", "valeur": len(r["gdf_clean"]), "icone": "✅", "couleur": COULEURS["succes"]},
        {"label": "Parcelles supprimées", "valeur": len(r["gdf_removed"]), "icone": "🗑️", "couleur": COULEURS["danger"]},
        {"label": "Anomalies détectées", "valeur": len(r["df_anomalies_flat"]), "icone": "⚠️", "couleur": COULEURS["attention"]},
        {"label": "Producteurs", "valeur": len(r["df_prod"]), "icone": "👥", "couleur": COULEURS["info"]},
    ])

st.write("")

# ---------------------------------------------------------------------------
# Parcours guidé
# ---------------------------------------------------------------------------
titre_section("🧭", "Parcours de travail")

etapes = [
    ("📂", "Import & Pipeline",
     "Chargez le classeur Excel et le GeoJSON des parcelles, ajustez les seuils, "
     "puis lancez le pipeline complet (résultats mis en cache)."),
    ("⚠️", "Anomalies",
     "Parcourez chaque catégorie d'anomalies, sélectionnez des lignes et appliquez des "
     "actions par lot. Les décisions sont sauvegardées durablement."),
    ("🗺️", "Carte",
     "Visualisez forêts, intersections, proximité et statut des parcelles sur une carte "
     "interactive, avec seuil de proximité ajustable."),
    ("📊", "Indicateurs",
     "Tableau de bord avec KPIs et graphiques, recalculés automatiquement en tenant "
     "compte des décisions manuelles."),
    ("💾", "Export",
     "Générez et téléchargez tous les livrables finaux : rapport Excel, GeoJSON nettoyé, "
     "export Power BI, carte HTML."),
]

cols = st.columns(len(etapes))
for i, (col, (icone, titre, desc)) in enumerate(zip(cols, etapes), start=1):
    with col:
        st.markdown(
            f"""
            <div class="qc-feature">
                <h4><span class="qc-feature-num">{i}</span>{icone} {titre}</h4>
                <p>{desc}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.write("")
st.divider()

c1, c2 = st.columns([3, 1])
with c1:
    st.caption(
        "Pipeline original conçu par **Ouehi Benedict Guy-Mario** — interface Streamlit ajoutée "
        "pour la revue interactive des anomalies, la cartographie et les indicateurs."
    )
with c2:
    if r is not None:
        st.markdown(badge("Pipeline exécuté", "succes"), unsafe_allow_html=True)
    else:
        st.markdown(badge("En attente de données", "neutre"), unsafe_allow_html=True)
