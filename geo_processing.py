"""
geo_processing.py
Calculs géospatiaux : surfaces, centroïdes, doublons, chevauchements,
géométries invalides, distances aux forêts, suppression des doublons.
Auteur : Ouehi Benedict Guy-Mario
"""

import os
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.validation import make_valid
from shapely.ops import unary_union
from shapely.geometry import box, Polygon, MultiPolygon
from shapely.strtree import STRtree

from config import CONFIG
from utils import find_col


# ---------------------------------------------------------------------------
# Calculs de base
# ---------------------------------------------------------------------------

def compute_area_centroid(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Calcule les surfaces en hectares et les centroïdes (coordonnées WGS84)."""
    if gdf.crs is None:
        gdf = gdf.set_crs(CONFIG["crs_geog"])

    geom_types = gdf.geometry.geom_type.value_counts()
    print("[GEO] Types de géométries :", geom_types.to_dict())

    gdf_metric = gdf.to_crs(CONFIG["crs_metric"]).copy()
    gdf_metric["surface_calculee_ha"] = gdf_metric.geometry.area / 10_000.0

    gdf_geo = gdf_metric.to_crs(CONFIG["crs_geog"]).copy()
    gdf_geo["longitude_centroid"] = gdf_geo.geometry.centroid.x
    gdf_geo["latitude_centroid"]  = gdf_geo.geometry.centroid.y

    return gdf_geo


# ---------------------------------------------------------------------------
# Détections
# ---------------------------------------------------------------------------

def detect_doublons_geometriques(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Détecte les doublons géométriques exacts (même WKT)."""
    tmp = gdf.copy()
    tmp["geom_wkt"] = tmp.geometry.apply(lambda g: g.wkt)
    doublons = tmp[tmp.duplicated(subset="geom_wkt", keep=False)].drop(columns=["geom_wkt"])
    print(f"[DOUBLONS GEO] {len(doublons)} géométries en doublon détectées")
    return doublons


def detect_doublons_attributs(gdf: gpd.GeoDataFrame, col: str = "id_norm") -> gpd.GeoDataFrame:
    """Détecte les doublons basés sur la colonne `col`."""
    if col not in gdf.columns:
        return gpd.GeoDataFrame(columns=gdf.columns)
    doublons = gdf[gdf.duplicated(subset=col, keep=False)].copy()
    print(f"[DOUBLONS ATTR] {len(doublons)} doublons attributaires sur '{col}'")
    return doublons


# def detect_invalides_et_corriger(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
#     """Détecte les géométries invalides et les corrige avec make_valid."""
#     invalides = gdf[~gdf.is_valid].copy()
#     if not invalides.empty:
#         print(f"[GEO] {len(invalides)} géométries invalides — correction en cours...")
#         gdf["geometry"] = gdf.geometry.apply(make_valid)
#         print(f"[GEO] {len(invalides)} géométries corrigées.")
#     else:
#         print("[GEO] Aucune géométrie invalide détectée.")
#     return invalides

def detect_invalides_et_corriger(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Détecte les géométries invalides et les corrige avec make_valid() + buffer(0).
    Pour les MultiPolygon, garde le polygone ayant la plus grande surface.
    """
    invalides = gdf[~gdf.is_valid].copy()
    
    if not invalides.empty:
        print(f"[GEO] {len(invalides)} géométries invalides — correction en cours...")
        
        def corriger_geometrie(geom):
            """Corrige une géométrie invalide avec make_valid() + buffer(0)."""
            try:
                # 1. Correction avec make_valid()
                geom_corrige = make_valid(geom)
                
                # 2. Nettoyage avec buffer(0)
                geom_corrige = geom_corrige.buffer(0)
                
                # 3. Cas des MultiPolygon → garder le plus grand
                if geom_corrige.geom_type == 'MultiPolygon':
                    # Si plusieurs polygones, garder celui avec la plus grande surface
                    if len(geom_corrige.geoms) > 0:
                        # Trier par surface décroissante
                        polygones = sorted(geom_corrige.geoms, key=lambda g: g.area, reverse=True)
                        geom_corrige = polygones[0]
                    else:
                        # Si la géométrie est vide, créer un petit polygone autour du centroïde
                        if hasattr(geom, 'centroid') and not geom.centroid.is_empty:
                            geom_corrige = geom.centroid.buffer(0.0001)
                        else:
                            # Dernier recours : polygone de 1m x 1m
                            geom_corrige = box(0, 0, 1, 1)
                
                # 4. Vérification finale
                if geom_corrige.is_empty or not geom_corrige.is_valid:
                    # Fallback : si la correction échoue, utiliser un buffer simple
                    geom_corrige = geom.buffer(0.0001)
                    if geom_corrige.is_empty or not geom_corrige.is_valid:
                        # Dernier recours
                        if hasattr(geom, 'centroid') and not geom.centroid.is_empty:
                            geom_corrige = geom.centroid.buffer(0.0001)
                        else:
                            geom_corrige = box(0, 0, 1, 1)
                
                return geom_corrige
                
            except Exception as e:
                print(f"   ⚠️ Erreur de correction pour une géométrie : {e}")
                # Fallback : garder la géométrie originale
                return geom
        
        # Appliquer la correction à toutes les géométries
        gdf["geometry"] = gdf.geometry.apply(corriger_geometrie)
        
        # Vérifier combien de géométries sont maintenant valides
        nb_valides_apres = gdf.is_valid.sum()
        print(f"[GEO] {len(invalides)} géométries corrigées. {nb_valides_apres} valides après correction.")
        
    else:
        print("[GEO] Aucune géométrie invalide détectée.")
    
    return invalides


def detect_chevauchements(gdf: gpd.GeoDataFrame, seuil: float = None) -> pd.DataFrame:
    """
    Détecte les paires de parcelles dont le chevauchement dépasse `seuil`.
    Retourne un DataFrame (Id_1, Id_2, Taux_chevauchement_%).
    """
    if seuil is None:
        seuil = CONFIG["seuil_chevauchement"]

    gdf_m = gdf.to_crs(CONFIG["crs_metric"]).copy().reset_index(drop=True)
    sindex = gdf_m.sindex

    chev = []
    for idx, geom in enumerate(gdf_m.geometry):
        possible = list(sindex.intersection(geom.bounds))
        for j in possible:
            if j <= idx:
                continue
            other = gdf_m.geometry.iloc[j]
            if not geom.intersects(other):
                continue
            inter = geom.intersection(other)
            if inter.is_empty:
                continue
            ratio = inter.area / min(geom.area, other.area)
            if ratio > seuil:
                id1 = gdf_m.at[idx, "id_norm"] if "id_norm" in gdf_m.columns else str(idx)
                id2 = gdf_m.at[j,   "id_norm"] if "id_norm" in gdf_m.columns else str(j)
                chev.append((id1, id2, round(ratio * 100, 2)))

    chev_df = pd.DataFrame(chev, columns=["Id_1", "Id_2", "Taux_chevauchement_%"])
    print(f"[CHEVAUCHEMENT] {len(chev_df)} paires détectées (seuil: {seuil * 100}%)")
    return chev_df


def comparer_surfaces(df_plant: pd.DataFrame, gdf: gpd.GeoDataFrame) -> pd.DataFrame:
    """Compare les superficies déclarées (Excel) aux surfaces géodésiques (GeoJSON)."""
    plant_code = find_col(df_plant, ["code_plantation", "code_plant"])
    surf_col   = find_col(df_plant, ["superficie", "ha"])
    if plant_code is None or surf_col is None:
        raise ValueError("Colonnes nécessaires introuvables dans Plantations.")

    df_plant = df_plant.copy()
    df_plant["code_plantation_norm"] = df_plant[plant_code].astype(str).str.strip().str.upper()
    df_plant[surf_col] = pd.to_numeric(df_plant[surf_col], errors="coerce")

    merged = df_plant.merge(
        gdf[["id_norm", "surface_calculee_ha"]],
        left_on="code_plantation_norm",
        right_on="id_norm",
        how="left",
        suffixes=("_decl", "_calc"),
    )
    merged["ecart_surface_pct"] = np.abs(
        (merged[surf_col] - merged["surface_calculee_ha"]) / merged[surf_col] * 100
    )
    anomalies = merged[merged["ecart_surface_pct"] > CONFIG["seuil_ecart_surface"]].copy()
    print(f"[SURFACE] {len(anomalies)} écarts > {CONFIG['seuil_ecart_surface']}% détectés")
    return anomalies


# def calcul_distance_forets(gdf: gpd.GeoDataFrame, foret_path: str = None) -> gpd.GeoDataFrame:
#     """Calcule la distance de chaque parcelle aux forêts classées (en mètres)."""
#     if foret_path is None:
#         foret_path = CONFIG["foret_file"]

#     gdf_out = gdf.copy()
#     if not foret_path or not os.path.exists(foret_path):
#         gdf_out["distance_foret_m"] = float("nan")
#         print("[FORET] Aucun fichier de forêts fourni — distances non calculées.")
#         return gdf_out

#     try:
#         foret      = gpd.read_file(foret_path)
#         foret_m    = foret.to_crs(CONFIG["crs_metric"])
#         union_foret = unary_union(foret_m.geometry)

#         gdf_m = gdf_out.to_crs(CONFIG["crs_metric"])
#         gdf_m["distance_foret_m"] = gdf_m.geometry.apply(lambda g: g.distance(union_foret))
#         gdf_out["distance_foret_m"] = gdf_m["distance_foret_m"].values
#         print("[FORET] Distances aux forêts calculées (m).")
#     except Exception as e:
#         print(f"[FORET] Erreur : {e}")
#         gdf_out["distance_foret_m"] = float("nan")

#     return gdf_out

def calcul_distance_forets(gdf: gpd.GeoDataFrame, foret_path: str = None) -> gpd.GeoDataFrame:
    """Calcule la distance de chaque parcelle aux forêts classées (en mètres)."""
    if foret_path is None:
        foret_path = CONFIG["foret_file"]

    gdf_out = gdf.copy()
    if not foret_path or not os.path.exists(foret_path):
        gdf_out["distance_foret_m"] = float("nan")
        gdf_out["intersection_foret"] = False
        print("[FORET] Aucun fichier de forêts fourni — distances non calculées.")
        return gdf_out

    try:
        # 1. Chargement des forêts
        foret = gpd.read_file(foret_path)
        print(f"[FORET] {len(foret)} polygones forestiers chargés")
        
        # 2. Projection en métrique
        foret_m = foret.to_crs(CONFIG["crs_metric"])
        
        # 3. FILTRAGE : Garder uniquement les géométries valides et non vides
        mask_valide = foret_m.geometry.notna() & ~foret_m.geometry.is_empty & foret_m.is_valid
        foret_valide = foret_m[mask_valide].copy()
        
        if foret_valide.empty:
            print("[FORET] ⚠️ Aucune forêt valide après filtrage.")
            gdf_out["distance_foret_m"] = float("nan")
            gdf_out["intersection_foret"] = False
            return gdf_out
        
        print(f"[FORET] {len(foret_valide)} forêts valides après filtrage")
        
        # 4. Vérification que la colonne geometry contient bien des objets Shapely
        # Si ce n'est pas le cas, les convertir
        if not all(isinstance(g, (Polygon, MultiPolygon)) for g in foret_valide.geometry):
            print("[FORET] ⚠️ Certaines géométries ne sont pas des Polygons. Filtrage supplémentaire...")
            # Garder uniquement les Polygons et MultiPolygons
            foret_valide = foret_valide[
                foret_valide.geometry.apply(lambda g: isinstance(g, (Polygon, MultiPolygon)))
            ]
        
        # 5. Union des forêts
        union_foret = unary_union(foret_valide.geometry.tolist())
        
        # Vérifier que union_foret est valide
        if union_foret.is_empty:
            print("[FORET] ⚠️ L'union des forêts est vide.")
            gdf_out["distance_foret_m"] = float("nan")
            gdf_out["intersection_foret"] = False
            return gdf_out
        
        print(f"[FORET] Union des forêts réalisée (type: {union_foret.geom_type})")
        
        # 6. Projection des parcelles
        gdf_m = gdf_out.to_crs(CONFIG["crs_metric"])
        
        # 7. Calcul des distances
        gdf_m["distance_foret_m"] = gdf_m.geometry.apply(lambda g: g.distance(union_foret))
        
        # 8. Détection des intersections
        def check_intersection(geom):
            if geom.is_empty or not geom.is_valid:
                return False
            for f in foret_valide.geometry:
                if geom.intersects(f):
                    return True
            return False
        
        gdf_m["intersection_foret"] = gdf_m.geometry.apply(check_intersection)
        
        # 9. Transfert des résultats
        gdf_out["distance_foret_m"] = gdf_m["distance_foret_m"].values
        gdf_out["intersection_foret"] = gdf_m["intersection_foret"].values
        
        # 10. Statistiques
        nb_proches = (gdf_m["distance_foret_m"] < 1000).sum()
        nb_intersect = gdf_m["intersection_foret"].sum()
        print(f"[FORET] Distances calculées:")
        print(f"   - Parcelles < 100m d'une forêt: {nb_proches}")
        print(f"   - Parcelles intersectant une forêt: {nb_intersect}")
        
    except Exception as e:
        print(f"[FORET] Erreur : {e}")
        gdf_out["distance_foret_m"] = float("nan")
        gdf_out["intersection_foret"] = False

    return gdf_out

def calcul_distance_forets_optimise(gdf: gpd.GeoDataFrame, foret_path: str = None) -> gpd.GeoDataFrame:
    """Version optimisée avec STRtree."""
    if foret_path is None:
        foret_path = CONFIG["foret_file"]

    gdf_out = gdf.copy()
    if not foret_path or not os.path.exists(foret_path):
        gdf_out["distance_foret_m"] = float("nan")
        print("[FORET] Aucun fichier de forêts fourni — distances non calculées.")
        return gdf_out

    try:
        foret = gpd.read_file(foret_path)
        foret_m = foret.to_crs(CONFIG["crs_metric"])
        
        # Index spatial sur les forêts (plus rapide que unary_union)
        tree = STRtree(foret_m.geometry)
        
        gdf_m = gdf_out.to_crs(CONFIG["crs_metric"])
        
        # Calcul de la distance à la forêt la plus proche
        def distance_to_nearest_forest(geom):
            # Récupère la géométrie de forêt la plus proche
            nearest = tree.nearest(geom)
            if nearest is not None:
                return geom.distance(nearest)
            return float("nan")
        
        gdf_m["distance_foret_m"] = gdf_m.geometry.apply(distance_to_nearest_forest)
        gdf_out["distance_foret_m"] = gdf_m["distance_foret_m"].values
        print("[FORET] Distances aux forêts calculées (m).")
    except Exception as e:
        print(f"[FORET] Erreur : {e}")
        gdf_out["distance_foret_m"] = float("nan")

    return gdf_out


# ---------------------------------------------------------------------------
# Nettoyage
# ---------------------------------------------------------------------------

def supprimer_doublons(
    gdf: gpd.GeoDataFrame,
    doublons_geo: gpd.GeoDataFrame,
    doublons_attr: gpd.GeoDataFrame,
) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Marque et sépare les géométries valides des doublons / invalides.

    Retourne
    --------
    gdf_clean   : parcelles conservées
    gdf_removed : parcelles supprimées
    """
    gdf = gdf.copy()
    gdf["statut_qualite"] = "VALIDE"

    if not doublons_geo.empty and "id_norm" in doublons_geo.columns:
        ids = doublons_geo["id_norm"].unique()
        gdf.loc[gdf["id_norm"].isin(ids), "statut_qualite"] = "DOUBLON_GEOMETRIQUE"

    if not doublons_attr.empty and "id_norm" in doublons_attr.columns:
        ids = doublons_attr["id_norm"].unique()
        gdf.loc[gdf["id_norm"].isin(ids), "statut_qualite"] = "DOUBLON_ATTRIBUT"

    gdf.loc[~gdf.is_valid, "statut_qualite"] = "INVALIDE"

    gdf_clean   = gdf[gdf["statut_qualite"] == "VALIDE"].copy()
    gdf_removed = gdf[gdf["statut_qualite"] != "VALIDE"].copy()

    print(f"[NETTOYAGE] {len(gdf_clean)} conservées | {len(gdf_removed)} supprimées/corrigées")
    return gdf_clean, gdf_removed
