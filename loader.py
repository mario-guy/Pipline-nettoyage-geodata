"""
loader.py
Chargement des données Excel / GeoJSON et vérification de la cohérence des identifiants.
Auteur : Ouehi Benedict Guy-Mario
"""

import pandas as pd
import geopandas as gpd

from utils import clean_column_names, find_col


def load_data(excel_path: str, geojson_path: str):
    """
    Charge et prépare les données depuis Excel et GeoJSON.

    Retourne
    --------
    df_prod : pd.DataFrame
    df_plant : pd.DataFrame
    gdf     : gpd.GeoDataFrame
    """
    print("[LOAD] Lecture des fichiers...")
    df_prod  = pd.read_excel(excel_path,  sheet_name="(1) Registre Producteurs")
    df_plant = pd.read_excel(excel_path,  sheet_name="(2) Registre Plantations")
    gdf      = gpd.read_file(geojson_path)

    df_prod  = clean_column_names(df_prod)
    df_plant = clean_column_names(df_plant)
    gdf      = clean_column_names(gdf)

    print(f"[LOAD] Producteurs: {df_prod.shape} | Plantations: {df_plant.shape} | GeoJSON: {gdf.shape}")
    return df_prod, df_plant, gdf


def check_id_coherence(df_prod: pd.DataFrame, df_plant: pd.DataFrame, gdf: gpd.GeoDataFrame):
    """
    Vérifie la cohérence des identifiants entre les trois sources.

    Retourne
    --------
    prod_wo_plant  : producteurs sans plantation
    plant_wo_prod  : plantations sans producteur
    plant_wo_geom  : plantations sans géométrie
    """
    prod_code  = find_col(df_prod,  ["code_producteur", "code_producteur_"])
    plant_code = find_col(df_plant, ["code_plantation",  "code_plant"])
    plant_prod = find_col(df_plant, ["code_producteur",  "code_producteur_"])
    geo_id     = find_col(gdf,      ["farms_id", "farmer_id", "farm_id", "id", "code", "plantation"])

    if prod_code is None:
        raise ValueError("Colonne 'Code Producteur' introuvable dans le registre producteurs.")
    if plant_code is None:
        raise ValueError("Colonne 'Code Plantation' introuvable dans le registre plantations.")

    # Normalisation
    if geo_id is None:
        gdf["id_norm"] = gdf.index.astype(str)
    else:
        gdf["id_norm"] = gdf[geo_id].astype(str).str.strip().str.upper()

    df_prod["code_producteur_norm"]  = df_prod[prod_code].astype(str).str.strip().str.upper()
    df_plant["code_plantation_norm"] = df_plant[plant_code].astype(str).str.strip().str.upper()

    if plant_prod is not None:
        df_plant["code_producteur_norm"] = df_plant[plant_prod].astype(str).str.strip().str.upper()
    else:
        df_plant["code_producteur_norm"] = (
            df_plant["code_plantation_norm"].str.replace(r"-P\d+$", "", regex=True)
        )

    prod_wo_plant = df_prod[~df_prod["code_producteur_norm"].isin(df_plant["code_producteur_norm"])]
    plant_wo_prod = df_plant[~df_plant["code_producteur_norm"].isin(df_prod["code_producteur_norm"])]
    plant_wo_geom = df_plant[~df_plant["code_plantation_norm"].isin(gdf["id_norm"])]

    print(f"[COHERENCE] Producteurs : {len(df_prod)} | sans plantation : {len(prod_wo_plant)}")
    print(f"[COHERENCE] Plantations : {len(df_plant)} | sans producteur : {len(plant_wo_prod)} | sans géométrie : {len(plant_wo_geom)}")

    return prod_wo_plant, plant_wo_prod, plant_wo_geom
