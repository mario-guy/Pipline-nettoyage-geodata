"""
main.py
Point d'entrée du pipeline complet de contrôle qualité géospatial.
Auteur : Ouehi Benedict Guy-Mario
Version : 2.1

Modules importés
----------------
config           → CONFIG (paramètres globaux)
loader           → load_data, check_id_coherence
geo_processing   → compute_area_centroid, detect_doublons_*, detect_invalides_et_corriger,
                   detect_chevauchements, comparer_surfaces, calcul_distance_forets, supprimer_doublons
excel_processing → traiter_doublons_excel, traiter_genre, corriger_annees_naissance,
                   traiter_superficies_excel, traiter_estimations, verifier_estimation_rendement_excel,
                   detecter_incoherences_volume_recolte, traiter_rendements,
                   traiter_coordonnees_complet, detecter_valeurs_manquantes
jointures        → faire_jointure_producteurs_plantations, croiser_excel_geojson
cartographie     → produire_carte_finale
reporting        → generer_rapport_excel, exporter_donnees_powerbi,
                   sauvegarder_journal_orphelins, sauvegarder_jointure_excel,
                   sauvegarder_croisement_excel, build_anomalies_sheet, anomalies_par_cooperative
"""

import os
import warnings
from datetime import datetime

import geopandas as gpd
import pandas as pd

warnings.filterwarnings("ignore")

# --- Imports internes ---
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
from cartographie import produire_carte_finale
from reporting import (
    build_anomalies_sheet,
    anomalies_par_cooperative,
    generer_rapport_excel,
    exporter_donnees_powerbi,
    sauvegarder_journal_orphelins,
    sauvegarder_jointure_excel,
    sauvegarder_croisement_excel,
)


def main():
    print("=" * 80)
    print("🚀 PIPELINE COMPLET DE CONTRÔLE QUALITÉ")
    print("=" * 80)
    print(f"📅 Début : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    os.makedirs(CONFIG["output_dir"], exist_ok=True)

    # =========================================================================
    # ÉTAPE 1 — Chargement
    # =========================================================================
    print("\n[ÉTAPE 1] Chargement des données")
    df_prod, df_plant, gdf = load_data(CONFIG["excel_file"], CONFIG["geojson_file"])

    # =========================================================================
    # ÉTAPE 2 — Cohérence des identifiants
    # =========================================================================
    print("\n[ÉTAPE 2] Vérification des identifiants")
    prod_wo_plant, plant_wo_prod, plant_wo_geom = check_id_coherence(df_prod, df_plant, gdf)

    # =========================================================================
    # ÉTAPE 3 — Calculs géospatiaux
    # =========================================================================
    print("\n[ÉTAPE 3] Calculs géospatiaux")
    gdf_geo = compute_area_centroid(gdf)

    # =========================================================================
    # ÉTAPE 4 — Détection des doublons géométriques
    # =========================================================================
    print("\n[ÉTAPE 4] Détection des doublons")
    doublons_geo  = detect_doublons_geometriques(gdf_geo)
    doublons_attr = detect_doublons_attributs(gdf_geo)

    # =========================================================================
    # ÉTAPE 5 — Validation et correction des géométries
    # =========================================================================
    print("\n[ÉTAPE 5] Validation des géométries")
    invalides = detect_invalides_et_corriger(gdf_geo)

    # =========================================================================
    # ÉTAPE 6 — Détection des chevauchements
    # =========================================================================
    print("\n[ÉTAPE 6] Détection des chevauchements")
    chevauchements = detect_chevauchements(gdf_geo)

    # =========================================================================
    # ÉTAPE 7 — Comparaison des surfaces Excel / GeoJSON
    # =========================================================================
    print("\n[ÉTAPE 7] Comparaison des surfaces")
    surf_incoh = comparer_surfaces(df_plant, gdf_geo)

    # =========================================================================
    # ÉTAPE 8 — Distance aux forêts
    # =========================================================================
    print("\n[ÉTAPE 8] Analyse des forêts")
    gdf_geo = calcul_distance_forets(gdf_geo)

    # =========================================================================
    # ÉTAPE 9 — Suppression des doublons
    # =========================================================================
    print("\n[ÉTAPE 9] Suppression des doublons")
    gdf_clean, gdf_removed = supprimer_doublons(gdf_geo, doublons_geo, doublons_attr)

    # =========================================================================
    # ÉTAPE 10 — Traitement des données Excel
    # =========================================================================
    print("\n[ÉTAPE 10] Traitement des données Excel")
    tous_les_journaux: dict = {}

    df_prod,  j = traiter_doublons_excel(df_prod,  "code_producteur_norm", "producteurs")
    tous_les_journaux["Doublons_Producteurs"] = j

    df_plant, j = traiter_doublons_excel(df_plant, "code_plantation_norm",  "plantations")
    tous_les_journaux["Doublons_Plantations"] = j

    df_prod,  j = traiter_genre(df_prod)
    tous_les_journaux["Genre"] = j

    df_prod,  j = corriger_annees_naissance(df_prod)
    tous_les_journaux["Annees_Naissance"] = j

    df_prod,  j = traiter_superficies_excel(df_prod)
    tous_les_journaux["Superficies"] = j

    df_prod,  j = traiter_estimations(df_prod)
    tous_les_journaux["Estimations"] = j

    df_plant, j = verifier_estimation_rendement_excel(df_plant)
    tous_les_journaux["Estimation_Rendement"] = j

    df_prod,  j = detecter_incoherences_volume_recolte(df_prod)
    tous_les_journaux["Volume_Recolte"] = j

    j = detecter_valeurs_manquantes(df_prod, df_plant)
    tous_les_journaux["Valeurs_Manquantes"] = j

    df_plant, j = traiter_rendements(df_plant)
    tous_les_journaux["Rendements"] = j

    df_plant, j = traiter_coordonnees_complet(df_plant)
    tous_les_journaux["Coordonnees"] = j

    # =========================================================================
    # ÉTAPE 11 — Jointure Producteurs ↔ Plantations
    # =========================================================================
    print("\n[ÉTAPE 11] Jointure Producteurs ↔ Plantations")
    df_jointure, resultats_jointure = faire_jointure_producteurs_plantations(df_prod, df_plant)

    # =========================================================================
    # ÉTAPE 12 — Croisement Excel ↔ GeoJSON
    # =========================================================================
    print("\n[ÉTAPE 12] Croisement Excel ↔ GeoJSON")
    resultats_croisement = croiser_excel_geojson(df_prod, df_plant, gdf_geo)

    # =========================================================================
    # ÉTAPE 13 — Indicateurs forêts + Carte interactive
    # =========================================================================
    print("\n[ÉTAPE 13] Carte interactive")

    gdf_clean["proche_foret"] = (
        gdf_clean["distance_foret_m"] < 1000
        if "distance_foret_m" in gdf_clean.columns
        else False
    )

    if os.path.exists(CONFIG["foret_file"]):
        try:
            foret_gdf    = gpd.read_file(CONFIG["foret_file"])
            foret_metric = foret_gdf.to_crs(CONFIG["crs_metric"])
            gdf_m        = gdf_clean.to_crs(CONFIG["crs_metric"])

            gdf_m["intersection_foret"] = gdf_m.geometry.apply(
                lambda g: any(g.intersects(f) for f in foret_metric.geometry)
            )
            gdf_clean["intersection_foret"] = gdf_m["intersection_foret"].values
            gdf_clean["nom_foret"] = gdf_clean["intersection_foret"].apply(
                lambda x: "Forêt classée" if x else None
            )
            gdf_clean = gdf_m.to_crs(CONFIG["crs_geog"])
            print("[CARTOGRAPHIE] Indicateurs d'intersection calculés.")
        except Exception as e:
            print(f"[CARTOGRAPHIE] ⚠️ Erreur : {e}")
            gdf_clean["intersection_foret"] = False
            gdf_clean["nom_foret"]          = None
    else:
        gdf_clean["intersection_foret"] = False
        gdf_clean["nom_foret"]          = None
        foret_gdf = None

    produire_carte_finale(gdf_clean, gdf_removed, foret_path=CONFIG["foret_file"])

    # =========================================================================
    # ÉTAPE 14 — Rapport principal
    # =========================================================================
    print("\n[ÉTAPE 14] Construction du rapport")
    anomalies = {
        "Prod_sans_plant":                  prod_wo_plant,
        "Plant_sans_prod":                  plant_wo_prod,
        "Plant_sans_geom":                  plant_wo_geom,
        "Doublons_geo":                     doublons_geo,
        "Doublons_attr":                    doublons_attr,
        "Geom_invalides":                   invalides,
        "Surfaces_incoherentes":            surf_incoh,
        "Chevauchements":                   chevauchements,
        "Parcelles_sans_producteur":        resultats_croisement["gdf_parcelles_sans_producteur"],
        "Ecarts_superficie_excel_geojson":  resultats_croisement["df_ecarts_superficie"],
    }

    df_anomalies_flat = build_anomalies_sheet(anomalies)
    df_anom_coop      = anomalies_par_cooperative(df_plant, df_anomalies_flat)

    df_synth_finale = pd.DataFrame({
        "Indicateur": [
            "Nombre total de parcelles",
            "Nombre de parcelles valides",
            "Nombre de parcelles invalides",
            "Surface totale avant nettoyage (ha)",
            "Surface totale après nettoyage (ha)",
            "Producteurs avec parcelle cartographiée",
            "Producteurs sans parcelle cartographiée",
            "Taux de couverture cartographique (%)",
            "Parcelles GeoJSON sans producteur",
            "Écarts superficie Excel/GeoJSON",
        ],
        "Valeur": [
            len(gdf_geo),
            len(gdf_clean),
            len(invalides) if invalides is not None else 0,
            round(gdf_geo["surface_calculee_ha"].sum(), 2)   if "surface_calculee_ha" in gdf_geo.columns   else 0,
            round(gdf_clean["surface_calculee_ha"].sum(), 2) if "surface_calculee_ha" in gdf_clean.columns else 0,
            resultats_croisement["nb_producteurs_avec_parcelle"],
            resultats_croisement["nb_producteurs_sans_parcelle"],
            resultats_croisement["taux_couverture_producteurs_pct"],
            resultats_croisement["nb_parcelles_sans_producteur"],
            resultats_croisement["nb_ecarts_superficie"],
        ],
    })

    generer_rapport_excel(df_prod, gdf_geo, anomalies, df_synth_finale,
                          df_anom_coop, tous_les_journaux=tous_les_journaux)

    # =========================================================================
    # ÉTAPE 15 — Sauvegarde fichiers auxiliaires
    # =========================================================================
    print("\n[ÉTAPE 15] Sauvegarde des fichiers auxiliaires")
    sauvegarder_journal_orphelins(resultats_croisement, resultats_jointure, CONFIG["output_dir"])
    sauvegarder_jointure_excel(df_jointure, resultats_jointure, CONFIG["output_dir"])
    sauvegarder_croisement_excel(resultats_croisement, CONFIG["output_dir"])

    # =========================================================================
    # ÉTAPE 16 — Export GeoJSON nettoyé
    # =========================================================================
    print("\n[ÉTAPE 16] Export GeoJSON nettoyé")
    geojson_path = os.path.join(CONFIG["output_dir"], CONFIG["output_geojson_clean"])
    gdf_clean.to_file(geojson_path, driver="GeoJSON")
    print(f"   ✅ {geojson_path}")

    # =========================================================================
    # ÉTAPE 17 — Export Power BI
    # =========================================================================
    print("\n[ÉTAPE 17] Export Power BI")
    if foret_gdf is None and os.path.exists(CONFIG["foret_file"]):
        try:
            foret_gdf = gpd.read_file(CONFIG["foret_file"])
        except Exception:
            foret_gdf = None

    exporter_donnees_powerbi(
        df_prod=df_prod,
        df_plant=df_plant,
        gdf_clean=gdf_clean,
        gdf_removed=gdf_removed,
        foret_gdf=foret_gdf,
        anomalies_dict=anomalies,
        resultats_croisement=resultats_croisement,
        output_dir=CONFIG["output_dir"],
    )

    # =========================================================================
    # RÉSUMÉ FINAL
    # =========================================================================
    print("\n" + "=" * 80)
    print("📊 RÉSUMÉ FINAL")
    print("=" * 80)
    print(f"  ├─ Parcelles initiales  : {len(gdf_geo)}")
    print(f"  ├─ Parcelles conservées : {len(gdf_clean)}")
    print(f"  ├─ Parcelles supprimées : {len(gdf_removed)}")
    print(f"  ├─ Anomalies détectées  : {len(df_anomalies_flat)}")
    print(f"  ├─ Taux de conformité   : {round(len(gdf_clean) / max(len(gdf_geo), 1) * 100, 1)}%")
    print(f"  └─ Rapport              : {CONFIG['output_rapport']}")

    print("\n📁 FICHIERS PRODUITS (output/) :")
    fichiers = [
        ("journal_fichier_geoorphelin.xlsx", ["Plantations_Orphelines", "Producteurs_Sans_Plantation", "Parcelles_sans_producteur"]),
        ("fichier_rapport.xlsx",             ["Summary", "Anomalies_Actions", "Journaux..."]),
        ("FICHIER_FINALE_excel_clean.xlsx",  ["Jointure_Complete", "Resume"]),
        ("fichier_producteur_parcellexcel.xlsx", ["Resume", "Prod_avec_parcelle", "Prod_sans_parcelle"]),
        ("donnees_powerbi.xlsx",             ["Parcelles_Valides", "Parcelles_Supprimees", "Forets_Classees",
                                              "Parcelles_Proches_Foret", "Parcelles_Intersect_Foret",
                                              "Statistiques_Globales", "Synthese_Anomalies", "Forets_Statistiques"]),
        ("parcelle_netoyer.geojson",         []),
        ("carte_finale.html",                []),
    ]
    for fichier, onglets in fichiers:
        print(f"  ├── {fichier}")
        for o in onglets:
            print(f"  │      ├── {o}")

    print(f"\n✅ Pipeline terminé avec succès !")
    print(f"📅 Fin : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
