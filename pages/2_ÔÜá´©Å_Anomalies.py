import streamlit as st

from anomalies_ui import reviewer_anomalies, reviewer_journal
from style import configurer_page, entete, ligne_kpi, titre_section, COULEURS, champ_recherche, paginer
import persistence

configurer_page("Anomalies", "⚠️")
entete("⚠️", "Revue des anomalies",
       "Sélectionnez les lignes concernées puis appliquez une action par lot. Chaque décision "
       "est enregistrée durablement et retrouvée à la prochaine session.")

if st.session_state.get("pipeline_results") is None:
    st.warning("Aucune donnée chargée. Rendez-vous d'abord dans **📂 Import & Pipeline**.")
    st.stop()

r = st.session_state.pipeline_results
anomalies = r["anomalies"]
journaux = r["tous_les_journaux"]

nb_total_anom = len(r["df_anomalies_flat"])
nb_decisions = len(persistence.charger_decisions())
ligne_kpi([
    {"label": "Anomalies géospatiales", "valeur": nb_total_anom, "icone": "⚠️", "couleur": COULEURS["attention"]},
    {"label": "Décisions enregistrées", "valeur": nb_decisions, "icone": "✅", "couleur": COULEURS["succes"]},
    {"label": "Catégories géospatiales", "valeur": 9, "icone": "🗂️", "couleur": COULEURS["info"]},
    {"label": "Journaux Excel", "valeur": 11, "icone": "📊", "couleur": COULEURS["accent"]},
])
st.write("")

onglet_geo, onglet_excel, onglet_bilan = st.tabs(
    ["🗺️  Anomalies géospatiales", "📊  Journaux de traitement Excel", "📋  Bilan des décisions"]
)

# ---------------------------------------------------------------------------
# Onglet 1 : anomalies géospatiales
# ---------------------------------------------------------------------------
with onglet_geo:
    sous_onglets = st.tabs([
        "Doublons géométriques", "Doublons attributaires", "Géométries invalides",
        "Chevauchements", "Écarts de superficie", "Prod. sans plantation",
        "Plant. sans producteur", "Plant. sans géométrie", "Parcelles sans producteur",
    ])

    with sous_onglets[0]:
        reviewer_anomalies(
            anomalies.get("Doublons_geo"), "Doublons_geo", key_col="id_norm",
            colonnes=["id_norm", "surface_calculee_ha", "longitude_centroid", "latitude_centroid"],
            titre="Doublons géométriques (WKT identique)",
            aide="Deux parcelles ou plus partagent exactement la même géométrie.",
            severite="critique",
        )

    with sous_onglets[1]:
        reviewer_anomalies(
            anomalies.get("Doublons_attr"), "Doublons_attr", key_col="id_norm",
            colonnes=["id_norm", "surface_calculee_ha", "statut_qualite"],
            titre="Doublons attributaires (identifiant en double)",
            aide="Plusieurs parcelles partagent le même identifiant normalisé.",
            severite="critique",
        )

    with sous_onglets[2]:
        reviewer_anomalies(
            anomalies.get("Geom_invalides"), "Geom_invalides", key_col="id_norm",
            colonnes=["id_norm", "surface_calculee_ha"],
            titre="Géométries invalides (corrigées automatiquement)",
            aide="Ces géométries étaient invalides et ont été corrigées (make_valid + buffer(0)). "
                 "Vérifiez la cohérence des surfaces résultantes.",
            severite="attention",
        )

    with sous_onglets[3]:
        chev = anomalies.get("Chevauchements")
        if chev is not None and not chev.empty:
            chev = chev.copy()
            chev["cle_paire"] = chev["Id_1"].astype(str) + " ↔ " + chev["Id_2"].astype(str)
        reviewer_anomalies(
            chev, "Chevauchements", key_col="cle_paire",
            colonnes=["Id_1", "Id_2", "Taux_chevauchement_%"],
            titre="Chevauchements entre parcelles",
            aide="Paires de parcelles dont la surface partagée dépasse le seuil configuré.",
            severite="attention",
        )

    with sous_onglets[4]:
        reviewer_anomalies(
            anomalies.get("Ecarts_superficie_excel_geojson"), "Ecarts_superficie", key_col="id_norm",
            colonnes=["code_plantation_norm", "id_norm", "ecart_surface_pct", "surface_calculee_ha"],
            titre="Écarts de superficie déclarée / calculée",
            aide="Écart en % entre la superficie déclarée dans Excel et la superficie géodésique.",
            severite="attention",
        )

    with sous_onglets[5]:
        reviewer_anomalies(
            anomalies.get("Prod_sans_plant"), "Prod_sans_plant", key_col="code_producteur_norm",
            colonnes=["code_producteur_norm"],
            titre="Producteurs sans plantation associée",
            severite="info",
        )

    with sous_onglets[6]:
        reviewer_anomalies(
            anomalies.get("Plant_sans_prod"), "Plant_sans_prod", key_col="code_plantation_norm",
            colonnes=["code_plantation_norm", "code_producteur_norm"],
            titre="Plantations sans producteur associé",
            severite="info",
        )

    with sous_onglets[7]:
        reviewer_anomalies(
            anomalies.get("Plant_sans_geom"), "Plant_sans_geom", key_col="code_plantation_norm",
            colonnes=["code_plantation_norm", "code_producteur_norm"],
            titre="Plantations sans géométrie correspondante",
            severite="info",
        )

    with sous_onglets[8]:
        reviewer_anomalies(
            anomalies.get("Parcelles_sans_producteur"), "Parcelles_sans_producteur", key_col="id_norm",
            colonnes=["id_norm", "motif_absence_producteur", "surface_calculee_ha"],
            titre="Parcelles GeoJSON sans producteur correspondant",
            severite="info",
        )

# ---------------------------------------------------------------------------
# Onglet 2 : journaux de traitement Excel (auto-corrections + signalements)
# ---------------------------------------------------------------------------
with onglet_excel:
    st.info(
        "Ces anomalies ont déjà été traitées automatiquement par le pipeline "
        "(correction, suppression ou signalement). Utilisez la sélection par lot pour "
        "marquer les lignes signalées **« À vérifier »** comme vérifiées, ou pour annuler "
        "une correction automatique en la marquant à corriger manuellement.",
        icon="ℹ️",
    )
    libelles = {
        "Doublons_Producteurs": "Doublons — Producteurs",
        "Doublons_Plantations": "Doublons — Plantations",
        "Genre": "Genre",
        "Annees_Naissance": "Années de naissance",
        "Superficies": "Superficies",
        "Estimations": "Estimations",
        "Estimation_Rendement": "Estimation du rendement",
        "Volume_Recolte": "Volume de récolte",
        "Valeurs_Manquantes": "Valeurs manquantes",
        "Rendements": "Rendements",
        "Coordonnees": "Coordonnées géographiques",
    }
    noms = list(libelles.keys())
    sous_onglets_excel = st.tabs([libelles[n] for n in noms])
    for tab, nom in zip(sous_onglets_excel, noms):
        with tab:
            reviewer_journal(journaux.get(nom, []), f"journal_{nom}", titre=libelles[nom],
                              severite="attention")

# ---------------------------------------------------------------------------
# Onglet 3 : bilan de toutes les décisions prises
# ---------------------------------------------------------------------------
with onglet_bilan:
    titre_section("📋", "Toutes les décisions manuelles enregistrées")
    df_decisions = persistence.charger_decisions()
    if df_decisions.empty:
        st.info("Aucune décision manuelle enregistrée pour l'instant.")
    else:
        ligne_kpi([
            {"label": "Décisions totales", "valeur": len(df_decisions), "icone": "🗂️", "couleur": COULEURS["info"]},
            {"label": "Types d'anomalies", "valeur": df_decisions["type_anomalie"].nunique(),
             "icone": "🏷️", "couleur": COULEURS["primaire"]},
            {"label": "Suppressions demandées", "valeur": int((df_decisions["decision"] == "SUPPRIMER").sum()),
             "icone": "🗑️", "couleur": COULEURS["danger"]},
        ])
        st.write("")
        df_affiche = champ_recherche(
            df_decisions, ["cle", "type_anomalie", "decision", "commentaire"],
            cle="bilan_decisions", placeholder="Rechercher une clé, un type, une décision...",
        )
        df_page = paginer(df_affiche, cle="bilan_decisions", taille_page=25)
        st.dataframe(df_page, width="stretch", hide_index=True)

        csv = df_decisions.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Télécharger le journal des décisions (CSV)", csv,
                            file_name="decisions_manuelles.csv", mime="text/csv")
