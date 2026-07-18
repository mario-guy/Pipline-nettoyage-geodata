"""
jointures.py
Jointures Producteurs ↔ Plantations et croisements Excel ↔ GeoJSON.
Auteur : Ouehi Benedict Guy-Mario
"""

import numpy as np
import pandas as pd
import geopandas as gpd

from config import CONFIG
from utils import find_col


def faire_jointure_producteurs_plantations(producteurs: pd.DataFrame, plantations: pd.DataFrame):
    """
    Effectue la jointure LEFT entre producteurs et plantations sur l'identifiant normalisé.

    Retourne
    --------
    df_jointure       : pd.DataFrame — jointure complète
    resultats         : dict          — statistiques et sous-ensembles orphelins
    """
    print("\n🔗 JOINTURE PRODUCTEURS ↔ PLANTATIONS")
    producteurs = producteurs.copy()
    plantations = plantations.copy()

    producteurs["id_normalise"] = producteurs["code_producteur_norm"]
    plantations["id_normalise"] = plantations["code_producteur_norm"]

    set_prod  = set(producteurs["id_normalise"].dropna())
    set_plant = set(plantations["id_normalise"].dropna())
    print(f"   Producteurs : {len(set_prod)} IDs uniques")
    print(f"   Plantations : {len(set_plant)} IDs uniques")

    df_jointure = producteurs.merge(plantations, on="id_normalise", how="left",
                                    suffixes=("_prod", "_plant"))

    plantations_orphelines  = set_plant - set_prod
    producteurs_sans_plant  = set_prod - set_plant
    prod_avec_plant         = len(set_prod & set_plant)

    print(f"\n📊 STATISTIQUES DE JOINTURE :")
    print(f"   Producteurs avec plantations  : {prod_avec_plant}/{len(set_prod)} "
          f"({prod_avec_plant / max(len(set_prod), 1) * 100:.1f}%)")
    print(f"   Plantations orphelines        : {len(plantations_orphelines)}")
    print(f"   Producteurs sans plantation   : {len(producteurs_sans_plant)}")

    df_orphelins  = plantations[plantations["id_normalise"].isin(plantations_orphelines)] if plantations_orphelines  else None
    df_sans_plant = producteurs[producteurs["id_normalise"].isin(producteurs_sans_plant)] if producteurs_sans_plant else None

    resultats = {
        "total_producteurs":           len(set_prod),
        "total_plantations":           len(set_plant),
        "producteurs_avec_plantations": prod_avec_plant,
        "producteurs_sans_plantation":  len(producteurs_sans_plant),
        "plantations_orphelines":       len(plantations_orphelines),
        "df_orphelins":                 df_orphelins,
        "df_sans_plant":                df_sans_plant,
    }
    return df_jointure, resultats


def croiser_excel_geojson(
    df_prod: pd.DataFrame,
    df_plant: pd.DataFrame,
    gdf: gpd.GeoDataFrame,
    seuil_ecart: float = None,
):
    """
    Croise les données Excel (producteurs + plantations) avec les géométries GeoJSON.

    Retourne un dictionnaire de résultats contenant les sous-ensembles et statistiques.
    """
    if seuil_ecart is None:
        seuil_ecart = CONFIG["seuil_ecart_surface"]
    print("\n🗺️  CROISEMENT EXCEL ↔ GEOJSON")

    surf_col = find_col(df_plant, ["superficie", "ha"])
    if surf_col:
        df_plant = df_plant.copy()
        df_plant[surf_col] = pd.to_numeric(df_plant[surf_col], errors="coerce")

    # Fusion plantations × géométries
    df_plant_geo = df_plant.merge(
        gdf[["id_norm", "surface_calculee_ha"]],
        left_on="code_plantation_norm",
        right_on="id_norm",
        how="left",
        indicator=True,
    )
    df_plant_avec_geom = df_plant_geo[df_plant_geo["_merge"] == "both"].copy()
    df_plant_sans_geom = df_plant_geo[df_plant_geo["_merge"] == "left_only"].copy()

    # Producteurs avec / sans parcelle cartographiée
    ids_prod_valides     = set(df_prod["code_producteur_norm"].dropna())
    ids_prod_avec_parc   = set(df_plant_avec_geom["code_producteur_norm"].dropna()) & ids_prod_valides

    df_prod_avec_parcelle  = df_prod[df_prod["code_producteur_norm"].isin(ids_prod_avec_parc)].copy()
    df_prod_sans_parcelle  = df_prod[~df_prod["code_producteur_norm"].isin(ids_prod_avec_parc)].copy()

    # Parcelles GeoJSON sans producteur correspondant
    ids_plant_valides = set(df_plant["code_plantation_norm"].dropna())
    gdf_cas_a = gdf[~gdf["id_norm"].isin(ids_plant_valides)].copy()
    gdf_cas_a["motif_absence_producteur"] = "Aucune plantation Excel ne référence cette parcelle"

    df_plant_prod_invalide = df_plant_avec_geom[
        ~df_plant_avec_geom["code_producteur_norm"].isin(ids_prod_valides)
    ]
    gdf_cas_b = gdf[gdf["id_norm"].isin(set(df_plant_prod_invalide["id_norm"].dropna()))].copy()
    gdf_cas_b["motif_absence_producteur"] = "Plantation liée à un code producteur introuvable dans le Registre Producteurs"

    gdf_psp = pd.concat([gdf_cas_a, gdf_cas_b], ignore_index=False)
    gdf_psp = gdf_psp[~gdf_psp.index.duplicated(keep="first")]

    # Écarts de superficie
    df_ecarts = pd.DataFrame()
    if surf_col and not df_plant_avec_geom.empty:
        df_plant_avec_geom["ecart_surface_pct"] = np.abs(
            (df_plant_avec_geom[surf_col] - df_plant_avec_geom["surface_calculee_ha"])
            / df_plant_avec_geom[surf_col] * 100
        )
        df_ecarts = df_plant_avec_geom[
            df_plant_avec_geom["ecart_surface_pct"] > seuil_ecart
        ].sort_values("ecart_surface_pct", ascending=False).copy()

    # Statistiques
    nb_prod_total       = len(df_prod)
    nb_avec_parc        = len(df_prod_avec_parcelle)
    nb_sans_parc        = len(df_prod_sans_parcelle)
    nb_psp              = len(gdf_psp)
    nb_ecarts           = len(df_ecarts)
    taux_couverture     = round(nb_avec_parc / max(nb_prod_total, 1) * 100, 1)

    print(f"   Producteurs avec parcelle cartographiée     : {nb_avec_parc}/{nb_prod_total} ({taux_couverture}%)")
    print(f"   Producteurs SANS parcelle cartographiée     : {nb_sans_parc}")
    print(f"   Parcelles GeoJSON sans producteur           : {nb_psp}")
    print(f"   Écarts de superficie > {seuil_ecart}%       : {nb_ecarts}")

    return {
        "df_prod_avec_parcelle":            df_prod_avec_parcelle,
        "df_prod_sans_parcelle":            df_prod_sans_parcelle,
        "gdf_parcelles_sans_producteur":    gdf_psp,
        "df_ecarts_superficie":             df_ecarts,
        "df_plant_sans_geom":              df_plant_sans_geom,
        "nb_producteurs_total":             nb_prod_total,
        "nb_producteurs_avec_parcelle":     nb_avec_parc,
        "nb_producteurs_sans_parcelle":     nb_sans_parc,
        "nb_parcelles_sans_producteur":     nb_psp,
        "nb_ecarts_superficie":             nb_ecarts,
        "taux_couverture_producteurs_pct":  taux_couverture,
    }
