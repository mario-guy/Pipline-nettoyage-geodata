"""
pipeline_runner.py
Ré-orchestration du pipeline (identique à main.py) mais sous forme de fonction
qui retourne tous les objets intermédiaires, pour une utilisation interactive
dans l'application Streamlit (pas d'écriture disque tant que l'utilisateur
ne l'a pas demandé explicitement).
"""

import os
import warnings

import geopandas as gpd
import pandas as pd

warnings.filterwarnings("ignore")

from config import CONFIG
from loader import load_data, check_id_coherence
from geo_processing import (
    compute_area_centroid,
    detect_doublons_geometriques,
    detect_doublons_attributs,
    detect_invalides_et_corriger,
    detect_chevauchements,
    comparer_surfaces,
    calcul_distance_forets,
    supprimer_doublons,
)
from excel_processing import (
    traiter_doublons_excel,
    traiter_genre,
    corriger_annees_naissance,
    traiter_superficies_excel,
    traiter_estimations,
    verifier_estimation_rendement_excel,
    detecter_incoherences_volume_recolte,
    traiter_rendements,
    traiter_coordonnees_complet,
    detecter_valeurs_manquantes,
)
from jointures import faire_jointure_producteurs_plantations, croiser_excel_geojson
from reporting import build_anomalies_sheet, anomalies_par_cooperative


def executer_pipeline(excel_path: str, geojson_path: str, foret_path: str = None,
                       seuil_chevauchement: float = None, seuil_ecart_surface: float = None,
                       annee_reference: int = None, progress_callback=None) -> dict:
    """
    Exécute le pipeline complet de contrôle qualité et retourne un dictionnaire
    contenant tous les objets intermédiaires nécessaires à l'application.
    """
    def _log(msg):
        if progress_callback:
            progress_callback(msg)

    # Overrides des seuils dans CONFIG (le pipeline original s'appuie dessus)
    if seuil_chevauchement is not None:
        CONFIG["seuil_chevauchement"] = seuil_chevauchement
    if seuil_ecart_surface is not None:
        CONFIG["seuil_ecart_surface"] = seuil_ecart_surface
    if annee_reference is not None:
        CONFIG["annee_reference"] = annee_reference
    if foret_path:
        CONFIG["foret_file"] = foret_path

    # ÉTAPE 1 — Chargement
    _log("Chargement des fichiers Excel et GeoJSON...")
    df_prod, df_plant, gdf = load_data(excel_path, geojson_path)

    # ÉTAPE 2 — Cohérence des identifiants
    _log("Vérification de la cohérence des identifiants...")
    prod_wo_plant, plant_wo_prod, plant_wo_geom = check_id_coherence(df_prod, df_plant, gdf)

    # ÉTAPE 3 — Calculs géospatiaux
    _log("Calcul des surfaces et centroïdes...")
    gdf_geo = compute_area_centroid(gdf)

    # ÉTAPE 4 — Doublons géométriques / attributaires
    _log("Détection des doublons géométriques et attributaires...")
    doublons_geo = detect_doublons_geometriques(gdf_geo)
    doublons_attr = detect_doublons_attributs(gdf_geo)

    # ÉTAPE 5 — Géométries invalides
    _log("Validation des géométries...")
    invalides = detect_invalides_et_corriger(gdf_geo)

    # ÉTAPE 6 — Chevauchements
    _log("Détection des chevauchements...")
    chevauchements = detect_chevauchements(gdf_geo)

    # ÉTAPE 7 — Comparaison des surfaces Excel/GeoJSON
    _log("Comparaison des surfaces déclarées / géodésiques...")
    surf_incoh = comparer_surfaces(df_plant, gdf_geo)

    # ÉTAPE 8 — Distance aux forêts
    _log("Analyse de la proximité aux forêts classées...")
    gdf_geo = calcul_distance_forets(gdf_geo, foret_path=CONFIG.get("foret_file"))

    # ÉTAPE 9 — Suppression des doublons
    _log("Séparation parcelles valides / supprimées...")
    gdf_clean, gdf_removed = supprimer_doublons(gdf_geo, doublons_geo, doublons_attr)

    # ÉTAPE 10 — Traitement Excel
    _log("Traitement des anomalies Excel (genre, âges, superficies, rendements...)...")
    tous_les_journaux: dict = {}

    df_prod, j = traiter_doublons_excel(df_prod, "code_producteur_norm", "producteurs")
    tous_les_journaux["Doublons_Producteurs"] = j
    df_plant, j = traiter_doublons_excel(df_plant, "code_plantation_norm", "plantations")
    tous_les_journaux["Doublons_Plantations"] = j
    df_prod, j = traiter_genre(df_prod)
    tous_les_journaux["Genre"] = j
    df_prod, j = corriger_annees_naissance(df_prod, annee_reference=annee_reference)
    tous_les_journaux["Annees_Naissance"] = j
    df_prod, j = traiter_superficies_excel(df_prod)
    tous_les_journaux["Superficies"] = j
    df_prod, j = traiter_estimations(df_prod)
    tous_les_journaux["Estimations"] = j
    df_plant, j = verifier_estimation_rendement_excel(df_plant)
    tous_les_journaux["Estimation_Rendement"] = j
    df_prod, j = detecter_incoherences_volume_recolte(df_prod)
    tous_les_journaux["Volume_Recolte"] = j
    j = detecter_valeurs_manquantes(df_prod, df_plant)
    tous_les_journaux["Valeurs_Manquantes"] = j
    df_plant, j = traiter_rendements(df_plant)
    tous_les_journaux["Rendements"] = j
    df_plant, j = traiter_coordonnees_complet(df_plant)
    tous_les_journaux["Coordonnees"] = j

    # ÉTAPE 11 — Jointure Producteurs <-> Plantations
    _log("Jointure Producteurs / Plantations...")
    df_jointure, resultats_jointure = faire_jointure_producteurs_plantations(df_prod, df_plant)

    # ÉTAPE 12 — Croisement Excel <-> GeoJSON
    _log("Croisement Excel / GeoJSON...")
    resultats_croisement = croiser_excel_geojson(df_prod, df_plant, gdf_geo)

    # ÉTAPE 13 — Indicateurs forêts sur gdf_clean
    _log("Calcul des intersections avec les forêts classées...")
    foret_gdf = None
    if CONFIG.get("foret_file") and os.path.exists(CONFIG["foret_file"]):
        try:
            foret_gdf = gpd.read_file(CONFIG["foret_file"])
            foret_metric = foret_gdf.to_crs(CONFIG["crs_metric"])
            gdf_m = gdf_clean.to_crs(CONFIG["crs_metric"])
            gdf_m["intersection_foret"] = gdf_m.geometry.apply(
                lambda g: any(g.intersects(f) for f in foret_metric.geometry)
            )
            gdf_clean["intersection_foret"] = gdf_m["intersection_foret"].values
            gdf_clean["nom_foret"] = gdf_clean["intersection_foret"].apply(
                lambda x: "Forêt classée" if x else None
            )
            gdf_clean = gdf_m.to_crs(CONFIG["crs_geog"])
        except Exception as e:
            _log(f"⚠️ Erreur forêts : {e}")
            gdf_clean["intersection_foret"] = False
            gdf_clean["nom_foret"] = None
    else:
        gdf_clean["intersection_foret"] = False
        gdf_clean["nom_foret"] = None

    # ÉTAPE 14 — Anomalies agrégées
    _log("Construction de la table d'anomalies consolidée...")
    anomalies = {
        "Prod_sans_plant": prod_wo_plant,
        "Plant_sans_prod": plant_wo_prod,
        "Plant_sans_geom": plant_wo_geom,
        "Doublons_geo": doublons_geo,
        "Doublons_attr": doublons_attr,
        "Geom_invalides": invalides,
        "Surfaces_incoherentes": surf_incoh,
        "Chevauchements": chevauchements,
        "Parcelles_sans_producteur": resultats_croisement["gdf_parcelles_sans_producteur"],
        "Ecarts_superficie_excel_geojson": resultats_croisement["df_ecarts_superficie"],
    }
    df_anomalies_flat = build_anomalies_sheet(anomalies)
    df_anom_coop = anomalies_par_cooperative(df_plant, df_anomalies_flat)

    df_synth_finale = pd.DataFrame({
        "Indicateur": [
            "Nombre total de parcelles", "Nombre de parcelles valides",
            "Nombre de parcelles invalides", "Surface totale avant nettoyage (ha)",
            "Surface totale après nettoyage (ha)", "Producteurs avec parcelle cartographiée",
            "Producteurs sans parcelle cartographiée", "Taux de couverture cartographique (%)",
            "Parcelles GeoJSON sans producteur", "Écarts superficie Excel/GeoJSON",
        ],
        "Valeur": [
            len(gdf_geo), len(gdf_clean),
            len(invalides) if invalides is not None else 0,
            round(gdf_geo["surface_calculee_ha"].sum(), 2) if "surface_calculee_ha" in gdf_geo.columns else 0,
            round(gdf_clean["surface_calculee_ha"].sum(), 2) if "surface_calculee_ha" in gdf_clean.columns else 0,
            resultats_croisement["nb_producteurs_avec_parcelle"],
            resultats_croisement["nb_producteurs_sans_parcelle"],
            resultats_croisement["taux_couverture_producteurs_pct"],
            resultats_croisement["nb_parcelles_sans_producteur"],
            resultats_croisement["nb_ecarts_superficie"],
        ],
    })

    _log("Pipeline terminé ✅")

    return {
        "df_prod": df_prod,
        "df_plant": df_plant,
        "gdf_geo": gdf_geo,
        "gdf_clean": gdf_clean,
        "gdf_removed": gdf_removed,
        "foret_gdf": foret_gdf,
        "anomalies": anomalies,
        "df_anomalies_flat": df_anomalies_flat,
        "df_anom_coop": df_anom_coop,
        "df_synth_finale": df_synth_finale,
        "tous_les_journaux": tous_les_journaux,
        "resultats_jointure": resultats_jointure,
        "resultats_croisement": resultats_croisement,
        "df_jointure": df_jointure,
    }
