"""
decisions_apply.py
Applique les décisions manuelles (GARDER / SUPPRIMER) enregistrées sur les
anomalies géospatiales, en déplaçant les parcelles entre gdf_clean et gdf_removed.
"""

import pandas as pd

import persistence

TYPES_GEO_ID_NORM = [
    "Doublons_geo", "Doublons_attr", "Geom_invalides",
    "Parcelles_sans_producteur", "Ecarts_superficie",
]


def appliquer_decisions_geo(gdf_clean, gdf_removed):
    """
    Retourne (gdf_clean_ajuste, gdf_removed_ajuste, nb_deplacements) en tenant compte
    des décisions manuelles GARDER/SUPPRIMER prises sur les anomalies identifiées par id_norm.
    """
    df_dec = persistence.charger_decisions()
    if df_dec.empty:
        return gdf_clean, gdf_removed, 0

    df_dec = df_dec[df_dec["type_anomalie"].isin(TYPES_GEO_ID_NORM)]
    if df_dec.empty:
        return gdf_clean, gdf_removed, 0

    suppr_ids = set(df_dec[df_dec["decision"] == "SUPPRIMER"]["cle"].astype(str))
    garder_ids = set(df_dec[df_dec["decision"] == "GARDER"]["cle"].astype(str)) - suppr_ids

    gdf_clean = gdf_clean.copy()
    gdf_removed = gdf_removed.copy()

    if "id_norm" not in gdf_clean.columns or "id_norm" not in gdf_removed.columns:
        return gdf_clean, gdf_removed, 0

    clean_ids = gdf_clean["id_norm"].astype(str)
    removed_ids = gdf_removed["id_norm"].astype(str)

    a_supprimer = gdf_clean[clean_ids.isin(suppr_ids)].copy()
    a_reintegrer = gdf_removed[removed_ids.isin(garder_ids)].copy()

    if not a_supprimer.empty:
        a_supprimer["statut_qualite"] = "SUPPRIME_MANUEL"
    if not a_reintegrer.empty:
        a_reintegrer["statut_qualite"] = "VALIDE"

    gdf_clean_new = pd.concat(
        [gdf_clean[~clean_ids.isin(suppr_ids)], a_reintegrer], ignore_index=False
    )
    gdf_removed_new = pd.concat(
        [gdf_removed[~removed_ids.isin(garder_ids)], a_supprimer], ignore_index=False
    )

    nb = len(a_supprimer) + len(a_reintegrer)
    return gdf_clean_new, gdf_removed_new, nb
