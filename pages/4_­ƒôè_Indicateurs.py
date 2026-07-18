import pandas as pd
import plotly.express as px
import streamlit as st

from decisions_apply import appliquer_decisions_geo
from style import configurer_page, entete, ligne_kpi, titre_section, COULEURS

configurer_page("Indicateurs", "📊")
entete("📊", "Tableau de bord",
       "Vue d'ensemble des indicateurs de qualité, recalculée avec les décisions manuelles.")

if st.session_state.get("pipeline_results") is None:
    st.warning("Aucune donnée chargée. Rendez-vous d'abord dans **📂 Import & Pipeline**.")
    st.stop()

r = st.session_state.pipeline_results
gdf_clean, gdf_removed, nb_maj = appliquer_decisions_geo(r["gdf_clean"], r["gdf_removed"])
if nb_maj:
    st.caption(f"ℹ️ Indicateurs recalculés avec {nb_maj} décision(s) manuelle(s) appliquée(s).")

anomalies = r["anomalies"]
df_prod = r["df_prod"]
resultats_croisement = r["resultats_croisement"]

PALETTE_SEQ = [COULEURS["primaire"], COULEURS["accent"], COULEURS["info"],
               COULEURS["attention"], COULEURS["danger"], COULEURS["neutre"]]

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
nb_total = len(r["gdf_geo"])
nb_valide = len(gdf_clean)
nb_supprime = len(gdf_removed)
taux_conformite = round(nb_valide / max(nb_total, 1) * 100, 1)
surface_totale = round(gdf_clean["surface_calculee_ha"].sum(), 1) if "surface_calculee_ha" in gdf_clean.columns else 0
surface_moy = round(gdf_clean["surface_calculee_ha"].mean(), 2) if "surface_calculee_ha" in gdf_clean.columns and nb_valide else 0
nb_anomalies_total = len(r["df_anomalies_flat"])
taux_couverture = resultats_croisement.get("taux_couverture_producteurs_pct", 0)

titre_section("📌", "Indicateurs clés")
ligne_kpi([
    {"label": "Parcelles totales", "valeur": nb_total, "icone": "🗺️", "couleur": COULEURS["info"]},
    {"label": "Parcelles valides", "valeur": nb_valide, "icone": "✅", "couleur": COULEURS["succes"],
     "delta": f"{taux_conformite}% conformité"},
    {"label": "Parcelles supprimées", "valeur": nb_supprime, "icone": "🗑️", "couleur": COULEURS["danger"]},
    {"label": "Anomalies détectées", "valeur": nb_anomalies_total, "icone": "⚠️", "couleur": COULEURS["attention"]},
])
st.write("")
ligne_kpi([
    {"label": "Surface totale valide (ha)", "valeur": surface_totale, "icone": "🌱", "couleur": COULEURS["primaire"]},
    {"label": "Surface moyenne (ha)", "valeur": surface_moy, "icone": "📐", "couleur": COULEURS["accent"]},
    {"label": "Producteurs", "valeur": len(df_prod), "icone": "👥", "couleur": COULEURS["info"]},
    {"label": "Couverture cartographique", "valeur": f"{taux_couverture}%", "icone": "🎯", "couleur": COULEURS["succes"]},
])

st.write("")
st.divider()

# ---------------------------------------------------------------------------
# Graphiques
# ---------------------------------------------------------------------------
titre_section("📈", "Analyse des anomalies")
g1, g2 = st.columns(2)

with g1:
    with st.container(border=True):
        st.markdown("**Répartition des anomalies par type**")
        counts = {k: len(v) for k, v in anomalies.items()
                  if hasattr(v, "__len__") and len(v) > 0}
        if counts:
            df_counts = pd.DataFrame({"Type": list(counts.keys()), "Nombre": list(counts.values())}
                                      ).sort_values("Nombre", ascending=True)
            fig = px.bar(df_counts, x="Nombre", y="Type", orientation="h",
                         color="Nombre", color_continuous_scale=["#FDEEDC", COULEURS["attention"]])
            fig.update_layout(showlegend=False, height=420, margin=dict(l=0, r=10, t=10, b=0),
                               plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig, width="stretch")
        else:
            st.success("Aucune anomalie détectée 🎉")

with g2:
    with st.container(border=True):
        st.markdown("**Statut des parcelles**")
        df_statut = pd.DataFrame({"Statut": ["Valides", "Supprimées"], "Nombre": [nb_valide, nb_supprime]})
        fig = px.pie(df_statut, names="Statut", values="Nombre", hole=0.55,
                     color="Statut", color_discrete_map={"Valides": COULEURS["primaire"],
                                                          "Supprimées": COULEURS["danger"]})
        fig.update_layout(height=420, margin=dict(l=0, r=0, t=10, b=0),
                           legend=dict(orientation="h", y=-0.1))
        st.plotly_chart(fig, width="stretch")

st.write("")
g3, g4 = st.columns(2)

with g3:
    with st.container(border=True):
        st.markdown("**Distribution des superficies (ha)**")
        if "surface_calculee_ha" in gdf_clean.columns and nb_valide:
            fig = px.histogram(gdf_clean, x="surface_calculee_ha", nbins=40,
                                labels={"surface_calculee_ha": "Superficie (ha)"},
                                color_discrete_sequence=[COULEURS["primaire"]])
            fig.update_layout(height=360, margin=dict(l=0, r=10, t=10, b=0),
                               plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Colonne de superficie indisponible.")

with g4:
    with st.container(border=True):
        st.markdown("**Distance aux forêts classées (m)**")
        if "distance_foret_m" in gdf_clean.columns and gdf_clean["distance_foret_m"].notna().any():
            fig = px.histogram(gdf_clean, x="distance_foret_m", nbins=40,
                                labels={"distance_foret_m": "Distance (m)"},
                                color_discrete_sequence=[COULEURS["accent"]])
            fig.add_vline(x=1000, line_dash="dash", line_color=COULEURS["danger"],
                          annotation_text="1000 m")
            fig.update_layout(height=360, margin=dict(l=0, r=10, t=10, b=0),
                               plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Distances aux forêts non disponibles (fichier forêts non fourni ?).")

st.write("")
st.divider()

titre_section("🏘️", "Anomalies par coopérative")
df_anom_coop = r["df_anom_coop"]
with st.container(border=True):
    if df_anom_coop is not None and not df_anom_coop.empty:
        max_coop = len(df_anom_coop)
        if max_coop <= 5:
            df_top = df_anom_coop
        else:
            top_n = st.slider("Nombre de coopératives affichées", 5, max_coop, min(15, max_coop))
            df_top = df_anom_coop.head(top_n)
        fig = px.bar(df_top, x=df_top.columns[0], y="Nb_anomalies", color="Nb_anomalies",
                     color_continuous_scale=["#FBEAE9", COULEURS["danger"]])
        fig.update_layout(height=420, xaxis_title="Coopérative", yaxis_title="Nombre d'anomalies",
                           plot_bgcolor="white", paper_bgcolor="white", coloraxis_showscale=False)
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("Pas d'agrégation par coopérative disponible (colonne coopérative introuvable).")

st.write("")
titre_section("🌲", "Intersections avec les forêts classées")
if "intersection_foret" in gdf_clean.columns:
    nb_intersect = int((gdf_clean["intersection_foret"] == True).sum())
    nb_proche = int((gdf_clean.get("distance_foret_m", pd.Series(dtype=float)) < 1000).sum())
    ligne_kpi([
        {"label": "Intersectent une forêt", "valeur": nb_intersect, "icone": "🔴", "couleur": COULEURS["danger"]},
        {"label": "Proches (< 1000 m)", "valeur": nb_proche, "icone": "🟠", "couleur": COULEURS["attention"]},
        {"label": "Éloignées", "valeur": (nb_valide - nb_intersect - nb_proche) if nb_valide else 0,
         "icone": "🟢", "couleur": COULEURS["succes"]},
    ])
