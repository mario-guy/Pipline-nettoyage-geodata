# """
# cartographie.py
# Génération de la carte interactive Folium avec couches forêts / parcelles.
# Auteur : Ouehi Benedict Guy-Mario
# """

# import os
# import pandas as pd
# import geopandas as gpd
# import folium
# from folium.plugins import Fullscreen, MeasureControl

# from config import CONFIG


# def produire_carte_finale(
#     gdf_clean: gpd.GeoDataFrame,
#     gdf_removed: gpd.GeoDataFrame,
#     foret_path: str = None,
#     output_path: str = None,
# ):
#     """
#     Génère la carte interactive HTML avec :
#     - Forêts classées (vert foncé transparent)
#     - Parcelles intersectant une forêt (rouge brique)
#     - Parcelles proches < 100 m (orange)
#     - Parcelles valides (vert)
#     - Parcelles supprimées (rouge)
#     """
#     if output_path is None:
#         output_path = os.path.join(CONFIG["output_dir"], CONFIG["output_map"])
#     if foret_path is None:
#         foret_path = CONFIG["foret_file"]

#     print("[CARTOGRAPHIE] Génération de la carte interactive...")

#     # --- Préparation ---
#     gdf_clean = gdf_clean.copy()
#     gdf_clean["statut"]        = "VALIDE"
#     gdf_clean["proche_foret"]  = gdf_clean.get("distance_foret_m", pd.Series([float("nan")] * len(gdf_clean))) < 100
#     gdf_clean["intersect_foret"] = gdf_clean.get("intersection_foret", pd.Series([False] * len(gdf_clean))) == True

#     if not gdf_removed.empty:
#         gdf_removed = gdf_removed.copy()
#         gdf_removed["statut"]          = "SUPPRIMEE"
#         gdf_removed["proche_foret"]    = False
#         gdf_removed["intersect_foret"] = False
#         gdf_map = pd.concat([gdf_clean, gdf_removed])
#     else:
#         gdf_map = gdf_clean

#     gdf_map = gdf_map.to_crs("EPSG:4326")
#     centre_lat = gdf_map.geometry.centroid.y.mean()
#     centre_lon = gdf_map.geometry.centroid.x.mean()

#     m = folium.Map(location=[centre_lat, centre_lon], zoom_start=10, tiles="CartoDB positron")
#     Fullscreen().add_to(m)
#     MeasureControl().add_to(m)

#     # --- Couche Forêts ---
#     if foret_path and os.path.exists(foret_path):
#         try:
#             gdf_foret = gpd.read_file(foret_path)
#             if gdf_foret.crs is None:
#                 gdf_foret = gdf_foret.set_crs(CONFIG["crs_geog"])
#             gdf_foret = gdf_foret.to_crs("EPSG:4326")

#             nom_col = next(
#                 (c for cand in ["nom", "name", "nom_foret", "foret", "designation"]
#                  for c in gdf_foret.columns if cand.lower() in c.lower()),
#                 None,
#             )
#             folium.GeoJson(
#                 gdf_foret,
#                 name=f"Forêts classées ({len(gdf_foret)})",
#                 style_function=lambda x: {
#                     "color": "#1b5e20", "fillColor": "#2e7d32",
#                     "fillOpacity": 0.3, "weight": 2, "dashArray": "5, 5",
#                 },
#                 tooltip=folium.GeoJsonTooltip(
#                     fields=[nom_col], aliases=["Forêt classée:"], localize=True
#                 ) if nom_col else None,
#             ).add_to(m)
#             print(f"[CARTOGRAPHIE] Forêts classées ajoutées ({len(gdf_foret)})")
#         except Exception as e:
#             print(f"[CARTOGRAPHIE] ⚠️ Erreur forêts : {e}")
#     else:
#         print("[CARTOGRAPHIE] ℹ️ Fichier forêts introuvable.")

#     # --- Helper couche ---
#     def _ajouter_couche(subset, nom, style, fields, aliases):
#         if subset.empty:
#             return
#         existing = [f for f in fields if f in subset.columns]
#         existing_aliases = [aliases[i] for i, f in enumerate(fields) if f in subset.columns]
#         folium.GeoJson(
#             subset,
#             name=nom,
#             style_function=lambda x, s=style: s,
#             tooltip=folium.GeoJsonTooltip(fields=existing, aliases=existing_aliases, localize=True),
#         ).add_to(m)

#     # --- Intersectent une forêt ---
#     _ajouter_couche(
#         gdf_map[gdf_map["intersect_foret"] == True],
#         f"Intersecte forêt ({(gdf_map['intersect_foret']==True).sum()})",
#         {"color": "#8B0000", "fillColor": "#DC143C", "fillOpacity": 0.7, "weight": 2, "dashArray": "4, 2"},
#         ["id_norm", "nom_foret", "surface_calculee_ha", "statut"],
#         ["ID:", "Forêt:", "Surface (ha):", "Statut:"],
#     )

#     # --- Proches (< 100 m) mais non intersectantes ---
#     _ajouter_couche(
#         gdf_map[(gdf_map["proche_foret"] == True) & (gdf_map["intersect_foret"] == False)],
#         f"Proche forêt <100m ({((gdf_map['proche_foret']==True) & (gdf_map['intersect_foret']==False)).sum()})",
#         {"color": "#FF8C00", "fillColor": "#FFA500", "fillOpacity": 0.6, "weight": 2, "dashArray": "3, 3"},
#         ["id_norm", "distance_foret_m", "surface_calculee_ha", "statut"],
#         ["ID:", "Distance (m):", "Surface (ha):", "Statut:"],
#     )

#     # --- Valides ---
#     _ajouter_couche(
#         gdf_map[(gdf_map["statut"] == "VALIDE") & (~gdf_map["proche_foret"]) & (~gdf_map["intersect_foret"])],
#         f"Valides ({((gdf_map['statut']=='VALIDE') & (~gdf_map['proche_foret']) & (~gdf_map['intersect_foret'])).sum()})",
#         {"color": "green", "fillColor": "green", "fillOpacity": 0.3, "weight": 1},
#         ["id_norm", "surface_calculee_ha", "statut"],
#         ["ID:", "Surface (ha):", "Statut:"],
#     )

#     # --- Supprimées ---
#     _ajouter_couche(
#         gdf_map[(gdf_map["statut"] == "SUPPRIMEE") & (~gdf_map["intersect_foret"]) & (~gdf_map["proche_foret"])],
#         f"Supprimées ({((gdf_map['statut']=='SUPPRIMEE') & (~gdf_map['intersect_foret']) & (~gdf_map['proche_foret'])).sum()})",
#         {"color": "red", "fillColor": "red", "fillOpacity": 0.3, "weight": 1},
#         ["id_norm", "surface_calculee_ha", "statut"],
#         ["ID:", "Surface (ha):", "Statut:"],
#     )

#     folium.LayerControl(collapsed=False).add_to(m)
#     m.save(output_path)
#     print(f"[CARTOGRAPHIE] Carte sauvegardée : {output_path}")
#     return m


"""
cartographie.py
Génération de la carte interactive Folium avec couches forêts / parcelles.
Auteur : Ouehi Benedict Guy-Mario
"""

import os
import pandas as pd
import geopandas as gpd
import folium
from folium.plugins import Fullscreen, MeasureControl

from config import CONFIG


def produire_carte_finale(
    gdf_clean: gpd.GeoDataFrame,
    gdf_removed: gpd.GeoDataFrame,
    foret_path: str = None,
    output_path: str = None,
    seuil_proximite: int = 100,  # Nouveau paramètre
):
    """
    Génère la carte interactive HTML avec :
    - Forêts classées (vert foncé transparent)
    - Parcelles intersectant une forêt (rouge brique)
    - Parcelles proches < seuil_proximite m (orange/jaune)
    - Parcelles très proches < 100 m (orange foncé)
    - Parcelles valides (vert)
    - Parcelles supprimées (rouge)
    
    Args:
        seuil_proximite: Seuil de distance pour les parcelles proches (défaut: 4000m)
    """
    if output_path is None:
        output_path = os.path.join(CONFIG["output_dir"], CONFIG["output_map"])
    if foret_path is None:
        foret_path = CONFIG["foret_file"]

    print("[CARTOGRAPHIE] Génération de la carte interactive...")
    print(f"[CARTOGRAPHIE] Seuil de proximité: {seuil_proximite}m")

    # --- Préparation ---
    gdf_clean = gdf_clean.copy()
    gdf_clean["statut"] = "VALIDE"
    
    # Calcul des indicateurs de proximité
    if "distance_foret_m" in gdf_clean.columns:
        # Proche selon le seuil (4000m)
        gdf_clean["proche_foret"] = gdf_clean["distance_foret_m"] < seuil_proximite
        # Très proche (< 100m) pour distinction visuelle
        gdf_clean["tres_proche_foret"] = gdf_clean["distance_foret_m"] < 100
    else:
        gdf_clean["proche_foret"] = False
        gdf_clean["tres_proche_foret"] = False
    
    gdf_clean["intersect_foret"] = gdf_clean.get("intersection_foret", pd.Series([False] * len(gdf_clean))) == True

    if not gdf_removed.empty:
        gdf_removed = gdf_removed.copy()
        gdf_removed["statut"] = "SUPPRIMEE"
        gdf_removed["proche_foret"] = False
        gdf_removed["tres_proche_foret"] = False
        gdf_removed["intersect_foret"] = False
        gdf_map = pd.concat([gdf_clean, gdf_removed])
    else:
        gdf_map = gdf_clean

    gdf_map = gdf_map.to_crs("EPSG:4326")
    centre_lat = gdf_map.geometry.centroid.y.mean()
    centre_lon = gdf_map.geometry.centroid.x.mean()

    m = folium.Map(location=[centre_lat, centre_lon], zoom_start=10, tiles="CartoDB positron")
    Fullscreen().add_to(m)
    MeasureControl().add_to(m)

    # --- Couche Forêts ---
    if foret_path and os.path.exists(foret_path):
        try:
            gdf_foret = gpd.read_file(foret_path)
            if gdf_foret.crs is None:
                gdf_foret = gdf_foret.set_crs(CONFIG["crs_geog"])
            gdf_foret = gdf_foret.to_crs("EPSG:4326")

            nom_col = next(
                (c for cand in ["nom", "name", "nom_foret", "foret", "designation"]
                 for c in gdf_foret.columns if cand.lower() in c.lower()),
                None,
            )
            folium.GeoJson(
                gdf_foret,
                name=f"Forêts classées ({len(gdf_foret)})",
                style_function=lambda x: {
                    "color": "#1b5e20", "fillColor": "#2e7d32",
                    "fillOpacity": 0.3, "weight": 2, "dashArray": "5, 5",
                },
                tooltip=folium.GeoJsonTooltip(
                    fields=[nom_col], aliases=["Forêt classée:"], localize=True
                ) if nom_col else None,
            ).add_to(m)
            print(f"[CARTOGRAPHIE] Forêts classées ajoutées ({len(gdf_foret)})")
        except Exception as e:
            print(f"[CARTOGRAPHIE] ⚠️ Erreur forêts : {e}")
    else:
        print("[CARTOGRAPHIE] ℹ️ Fichier forêts introuvable.")

    # --- Helper couche ---
    def _ajouter_couche(subset, nom, style, fields, aliases):
        if subset.empty:
            return
        existing = [f for f in fields if f in subset.columns]
        existing_aliases = [aliases[i] for i, f in enumerate(fields) if f in subset.columns]
        folium.GeoJson(
            subset,
            name=nom,
            style_function=lambda x, s=style: s,
            tooltip=folium.GeoJsonTooltip(fields=existing, aliases=existing_aliases, localize=True),
        ).add_to(m)

    # --- 1. Parcelles intersectant une forêt (priorité maximale) ---
    _ajouter_couche(
        gdf_map[gdf_map["intersect_foret"] == True],
        f"Intersecte forêt ({(gdf_map['intersect_foret']==True).sum()})",
        {"color": "#8B0000", "fillColor": "#DC143C", "fillOpacity": 0.7, "weight": 2, "dashArray": "4, 2"},
        ["id_norm", "nom_foret", "surface_calculee_ha", "statut"],
        ["ID:", "Forêt:", "Surface (ha):", "Statut:"],
    )

    # --- 2. Parcelles très proches (< 100m) mais non intersectantes ---
    _ajouter_couche(
        gdf_map[(gdf_map["tres_proche_foret"] == True) & (gdf_map["intersect_foret"] == False)],
        f"Très proche <100m ({((gdf_map['tres_proche_foret']==True) & (gdf_map['intersect_foret']==False)).sum()})",
        {"color": "#FF4500", "fillColor": "#FF4500", "fillOpacity": 0.7, "weight": 2, "dashArray": "3, 3"},
        ["id_norm", "distance_foret_m", "surface_calculee_ha", "statut"],
        ["ID:", "Distance (m):", "Surface (ha):", "Statut:"],
    )

    # --- 3. Parcelles proches (seuil_proximite) mais non très proches (<100m) et non intersectantes ---
    _ajouter_couche(
        gdf_map[(gdf_map["proche_foret"] == True) & 
                (gdf_map["tres_proche_foret"] == False) & 
                (gdf_map["intersect_foret"] == False)],
        f"Proche forêt (<{seuil_proximite}m) ({((gdf_map['proche_foret']==True) & (gdf_map['tres_proche_foret']==False) & (gdf_map['intersect_foret']==False)).sum()})",
        {"color": "#FF8C00", "fillColor": "#FFA500", "fillOpacity": 0.5, "weight": 1.5, "dashArray": "3, 3"},
        ["id_norm", "distance_foret_m", "surface_calculee_ha", "statut"],
        ["ID:", "Distance (m):", "Surface (ha):", "Statut:"],
    )

    # --- 4. Parcelles valides (non proches, non intersectantes) ---
    _ajouter_couche(
        gdf_map[(gdf_map["statut"] == "VALIDE") & 
                (~gdf_map["proche_foret"]) & 
                (~gdf_map["intersect_foret"])],
        f"Valides ({((gdf_map['statut']=='VALIDE') & (~gdf_map['proche_foret']) & (~gdf_map['intersect_foret'])).sum()})",
        {"color": "green", "fillColor": "green", "fillOpacity": 0.3, "weight": 1},
        ["id_norm", "surface_calculee_ha", "statut"],
        ["ID:", "Surface (ha):", "Statut:"],
    )

    # --- 5. Parcelles supprimées (non proches, non intersectantes) ---
    _ajouter_couche(
        gdf_map[(gdf_map["statut"] == "SUPPRIMEE") & 
                (~gdf_map["intersect_foret"]) & 
                (~gdf_map["proche_foret"])],
        f"Supprimées ({((gdf_map['statut']=='SUPPRIMEE') & (~gdf_map['intersect_foret']) & (~gdf_map['proche_foret'])).sum()})",
        {"color": "red", "fillColor": "red", "fillOpacity": 0.3, "weight": 1},
        ["id_norm", "surface_calculee_ha", "statut"],
        ["ID:", "Surface (ha):", "Statut:"],
    )

    # --- Légende enrichie ---
    legend_html = '''
    <div style="position: fixed; bottom: 50px; left: 50px; z-index: 1000; background: white; padding: 12px 15px; border-radius: 8px; box-shadow: 0 0 15px rgba(0,0,0,0.2); font-family: Arial, sans-serif; font-size: 12px; border: 1px solid #ddd; max-width: 250px;">
        <strong style="font-size: 14px;">📋 Légende</strong><br>
        <span style="color: #1b5e20; font-size: 16px;">⬛</span> Forêts classées<br>
        <span style="color: #DC143C; font-size: 16px;">⬛</span> Intersecte forêt<br>
        <span style="color: #FF4500; font-size: 16px;">⬛</span> Très proche (< 100m)<br>
        <span style="color: #FFA500; font-size: 16px;">⬛</span> Proche forêt (< 4000m)<br>
        <span style="color: green; font-size: 16px;">⬛</span> Parcelles valides<br>
        <span style="color: red; font-size: 16px;">⬛</span> Parcelles supprimées<br>
        <hr style="margin: 5px 0; border: 0.5px solid #eee;">
        <span style="font-size: 10px; color: gray;">🖱️ Cliquez sur une parcelle pour plus d'infos</span>
    </div>
    '''
    m.get_root().html.add_child(folium.Element(legend_html))

    folium.LayerControl(collapsed=False).add_to(m)
    m.save(output_path)
    print(f"[CARTOGRAPHIE] Carte sauvegardée : {output_path}")
    return m