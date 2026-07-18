"""
config.py
Configuration globale du pipeline géospatial.
Auteur : Ouehi Benedict Guy-Mario
"""

CONFIG = {
    # Fichiers d'entrée
    "excel_file": "cooperatives_data_TEST.xlsx",
    "geojson_file": "parcelles_TEST.geojson",
    "foret_file": r"Ouehi_guy_mario_GeoDataAnalyst\Forets_CI.geojson",

    # Fichiers de sortie
    "output_rapport":           "fichier_rapport.xlsx",
    "output_geojson_clean":     "parcelle_netoyer.geojson",
    "output_map":               "carte_finale.html",
    "output_jointure_excel":    "FICHIER_FINALE_excel_clean.xlsx",
    "output_croisement":        "fichier_producteur_parcellexcel.xlsx",
    "output_journal_orphelins": "journal_fichier_geoorphelin.xlsx",
    "output_powerbi":           "donnees_powerbi.xlsx",
    "output_dir":               "output",

    # Paramètres CRS
    "crs_geog":   "EPSG:4326",    # WGS84
    "crs_metric": "EPSG:32630",   # UTM zone 30N (Côte d'Ivoire)

    # Seuils
    "seuil_chevauchement":  0.15,
    "seuil_ecart_surface":  10.0,
    "seuil_rendement_max":  2000,
    "seuil_rendement_min":  100,
    "annee_reference":      2025,
}
