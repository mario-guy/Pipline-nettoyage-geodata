"""
reporting.py
Génération des rapports Excel, export Power BI et sauvegarde des fichiers de sortie.
Auteur : Ouehi Benedict Guy-Mario
"""

import os
from datetime import datetime

import numpy as np
import pandas as pd
import geopandas as gpd

from config import CONFIG
from utils import find_col


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _drop_geom(df):
    """Supprime la colonne geometry si elle est présente (pour écriture Excel)."""
    if "geometry" in df.columns:
        return df.drop(columns="geometry")
    return df


def _centroid_cols(gdf: gpd.GeoDataFrame) -> pd.DataFrame:
    """Ajoute lat/lon centroïdes et WKT, puis supprime la géométrie."""
    df = gdf.copy()
    df["latitude_centroid"]  = df.geometry.centroid.y
    df["longitude_centroid"] = df.geometry.centroid.x
    df["geometry_wkt"]       = df.geometry.apply(lambda g: g.wkt)
    return df.drop(columns="geometry")


# ---------------------------------------------------------------------------
# Construction de la feuille Anomalies_Actions
# ---------------------------------------------------------------------------

def build_anomalies_sheet(anomalies_dict: dict) -> pd.DataFrame:
    """Aplatit toutes les anomalies en une seule table structurée."""
    TYPE_MAP = {
        "Prod_sans_plant":               ("Prod_sans_plant",            "Producteur sans plantation",                       "code_producteur_norm"),
        "Plant_sans_prod":               ("Plant_sans_prod",            "Plantation sans producteur",                       "code_plantation_norm"),
        "Plant_sans_geom":               ("Plant_sans_geom",            "Plantation sans géométrie",                        "code_plantation_norm"),
        "Doublons_geo":                  ("Doublon Polygone",           "Géométrie identique",                              "id_norm"),
        "Doublons_attr":                 ("Doublon Attribut",           "Identifiant dupliqué",                             "id_norm"),
        "Geom_invalides":                ("Géométrie Invalide",         "Géométrie corrigée",                               "id_norm"),
        "Surfaces_incoherentes":         ("Surface incohérente",        f"Écart > {CONFIG['seuil_ecart_surface']}%",        "id_norm"),
        "Chevauchements":                ("Chevauchement",              "Chevauchement détecté",                            "Id_1"),
        "Parcelles_sans_producteur":     ("Parcelle sans producteur",   "Parcelle GeoJSON sans producteur correspondant",   "id_norm"),
        "Ecarts_superficie_excel_geojson": (
            "Écart superficie Excel/GeoJSON",
            f"Écart > {CONFIG['seuil_ecart_surface']}% (déclarée vs géodésique)",
            "id_norm",
        ),
    }
    rows = []
    for type_name, df in anomalies_dict.items():
        if not isinstance(df, (pd.DataFrame, gpd.GeoDataFrame)) or df.empty:
            continue
        if type_name not in TYPE_MAP:
            continue
        type_short, details, id_col = TYPE_MAP[type_name]
        for _, r in df.iterrows():
            rows.append({
                "Type":       type_short,
                "Farms_ID":   r.get(id_col, np.nan),
                "Farmer_ID":  r.get("code_producteur_norm", ""),
                "Details":    details,
                "Action":     "À vérifier" if "incoh" in type_name or type_name == "Chevauchements" else "Corrigé",
                "Farms_ID_2": r.get("Id_2", "") if type_name == "Chevauchements" else "",
            })
    return pd.DataFrame(rows)


def anomalies_par_cooperative(df_plant: pd.DataFrame, anomalies_df: pd.DataFrame) -> pd.DataFrame:
    """Agrège les anomalies par coopérative."""
    coop_col   = find_col(df_plant, ["cooperative", "groupe", "coop", "organisation"])
    plant_code = find_col(df_plant, ["code_plantation", "code_plant", "plantation"])
    if coop_col is None or plant_code is None or anomalies_df.empty:
        print("   ℹ️ Impossible d'agréger les anomalies par coopérative (colonnes manquantes)")
        return pd.DataFrame()

    merged = anomalies_df.merge(df_plant[[plant_code, coop_col]],
                                left_on="Farms_ID", right_on=plant_code, how="left")
    if merged[coop_col].isna().all():
        merged = anomalies_df.merge(df_plant[[plant_code, coop_col]],
                                    left_on="Farmer_ID", right_on=plant_code, how="left")

    res = merged.groupby(coop_col).size().reset_index(name="Nb_anomalies").sort_values("Nb_anomalies", ascending=False)
    print(f"   📊 {len(res)} coopératives avec anomalies")
    return res


def compute_summary_metrics(df_prod, gdf, anomalies_dict, df_synth_finale, df_anom_coop) -> pd.DataFrame:
    """Construit le tableau récapitulatif (onglet Summary du rapport)."""
    anomaly_ids: set = set()
    for v in anomalies_dict.values():
        if isinstance(v, (pd.DataFrame, gpd.GeoDataFrame)) and not v.empty:
            for col in ["id_norm", "Farms_ID", "Id_1", "Id_2"]:
                if col in v.columns:
                    anomaly_ids.update(v[col].dropna().astype(str).unique())

    nb_anom  = len(anomaly_ids)
    nb_total = len(gdf)
    taux     = round((1 - nb_anom / max(nb_total, 1)) * 100, 1)

    base = {
        "Nombre de parcelles":         nb_total,
        "Surface totale (ha)":         round(gdf["surface_calculee_ha"].sum(), 2) if "surface_calculee_ha" in gdf.columns else 0,
        "Nombre de producteurs":       df_prod["code_producteur_norm"].nunique() if "code_producteur_norm" in df_prod.columns else df_prod.shape[0],
        "Surface moyenne (ha)":        round(gdf["surface_calculee_ha"].mean(), 2) if "surface_calculee_ha" in gdf.columns else 0,
        "Surface médiane (ha)":        round(gdf["surface_calculee_ha"].median(), 2) if "surface_calculee_ha" in gdf.columns else 0,
        "Parcelles en anomalie":       nb_anom,
        "Taux de conformité (%)":      taux,
    }
    df_summary = pd.DataFrame({"Indicateur": list(base.keys()), "Valeur": list(base.values())})

    to_concat = [df_summary]
    if df_synth_finale is not None and not df_synth_finale.empty:
        to_concat.append(df_synth_finale)
    if df_anom_coop is not None and not df_anom_coop.empty:
        df_coop = df_anom_coop.rename(columns={df_anom_coop.columns[0]: "Indicateur", "Nb_anomalies": "Valeur"})
        to_concat.append(df_coop)

    return pd.concat(to_concat, ignore_index=True)


# ---------------------------------------------------------------------------
# Rapport principal
# ---------------------------------------------------------------------------

def generer_rapport_excel(df_prod, gdf, anomalies_dict, df_synth_finale, df_anom_coop,
                           tous_les_journaux: dict = None, output_path: str = None):
    """Génère le rapport principal multi-onglets (Summary + anomalies + journaux)."""
    if output_path is None:
        output_path = os.path.join(CONFIG["output_dir"], CONFIG["output_rapport"])

    df_anomalies_flat = build_anomalies_sheet(anomalies_dict)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_summary = compute_summary_metrics(df_prod, gdf, anomalies_dict, df_synth_finale, df_anom_coop)
        df_summary.to_excel(writer, sheet_name="Summary", index=False)
        df_anomalies_flat.to_excel(writer, sheet_name="Anomalies_Actions", index=False)

        for k, v in anomalies_dict.items():
            if isinstance(v, (pd.DataFrame, gpd.GeoDataFrame)) and not v.empty:
                _drop_geom(v).to_excel(writer, sheet_name=str(k)[:31], index=False)

        if tous_les_journaux:
            for nom, donnees in tous_les_journaux.items():
                df_j = pd.DataFrame(donnees) if isinstance(donnees, list) else donnees
                if isinstance(df_j, pd.DataFrame) and len(df_j) > 0:
                    sheet = f"Journal_{nom}"[:31]
                    df_j.to_excel(writer, sheet_name=sheet, index=False)
                    print(f"   📋 {sheet} : {len(df_j)} entrées")

    print(f"[REPORT] Rapport exporté : {output_path}")


# ---------------------------------------------------------------------------
# Export Power BI
# ---------------------------------------------------------------------------

def exporter_donnees_powerbi(df_prod, df_plant, gdf_clean, gdf_removed, foret_gdf,
                              anomalies_dict, resultats_croisement, output_dir: str = "output"):
    """Exporte toutes les tables nécessaires pour Power BI dans un fichier Excel multi-onglets."""
    os.makedirs(output_dir, exist_ok=True)
    chemin = os.path.join(output_dir, CONFIG["output_powerbi"])
    print("\n📊 EXPORT POUR POWER BI")

    with pd.ExcelWriter(chemin, engine="openpyxl") as writer:

        # --- Parcelles_Valides ---
        print("   Parcelles_Valides...")
        df_pv = _centroid_cols(gdf_clean)
        df_pv = df_pv.rename(columns={"id_norm": "id_parcelle", "statut_qualite": "statut"})
        if "statut" not in df_pv.columns:
            df_pv["statut"] = "VALIDE"
        df_pv["type_anomalie"] = "AUCUNE"
        df_pv["niveau_risque"] = "FAIBLE"

        for type_name, df_anom in anomalies_dict.items():
            if isinstance(df_anom, (pd.DataFrame, gpd.GeoDataFrame)) and not df_anom.empty and "id_norm" in df_anom.columns:
                mask = df_pv["id_parcelle"].isin(df_anom["id_norm"])
                df_pv.loc[mask, "type_anomalie"] = type_name.replace("_", " ")
                if type_name in ["Doublons_geo", "Chevauchements", "Parcelles_sans_producteur"]:
                    df_pv.loc[mask, "niveau_risque"] = "ÉLEVÉ"
                elif type_name in ["Surfaces_incoherentes", "Ecarts_superficie_excel_geojson"]:
                    df_pv.loc[mask, "niveau_risque"] = "MOYEN"

        if "code_plantation_norm" in df_plant.columns:
            cols_plant = [c for c in ["code_plantation_norm", "code_producteur_norm",
                                       "superficie_cacao_ha", "rendement_kg_ha"] if c in df_plant.columns]
            df_pv = df_pv.merge(df_plant[cols_plant], left_on="id_parcelle",
                                right_on="code_plantation_norm", how="left")

        cols_order = [c for c in ["id_parcelle", "latitude_centroid", "longitude_centroid",
                                   "statut", "surface_calculee_ha"] if c in df_pv.columns]
        df_pv = df_pv[cols_order + [c for c in df_pv.columns if c not in cols_order]]
        df_pv.to_excel(writer, sheet_name="Parcelles_Valides", index=False)
        print(f"      ✅ {len(df_pv)} parcelles")

        # --- Parcelles_Supprimees ---
        if not gdf_removed.empty:
            df_rm = _centroid_cols(gdf_removed)
            df_rm = df_rm.rename(columns={"id_norm": "id_parcelle", "statut_qualite": "statut"})
            if "statut" not in df_rm.columns:
                df_rm["statut"] = "SUPPRIMEE"
            df_rm.to_excel(writer, sheet_name="Parcelles_Supprimees", index=False)
            print(f"      ✅ {len(df_rm)} parcelles supprimées")

        # --- Forets_Classees ---
        if foret_gdf is not None and not foret_gdf.empty:
            df_for = _centroid_cols(foret_gdf)
            df_for["surface_foret_ha"] = foret_gdf.geometry.area / 10_000

            nom_col = next((c for c in df_for.columns
                            if c.lower() in ["nom", "name", "nom_foret", "foret", "designation"]), None)
            if nom_col:
                df_for = df_for.rename(columns={nom_col: "nom_foret"})
            else:
                id_series = df_for["id_norm"] if "id_norm" in df_for.columns else pd.Series(df_for.index.astype(str), index=df_for.index)
                df_for["nom_foret"] = id_series.apply(lambda x: f"Forêt_{x}")

            if "id_norm" in df_for.columns:
                df_for = df_for.rename(columns={"id_norm": "id_foret"})
            elif "id_foret" not in df_for.columns:
                df_for["id_foret"] = df_for.index.astype(str)

            df_for.to_excel(writer, sheet_name="Forets_Classees", index=False)
            print(f"      ✅ {len(df_for)} forêts classées")

        # --- Parcelles_Proches_Foret ---
        if "distance_foret_m" in gdf_clean.columns:
            df_prox = _centroid_cols(gdf_clean[gdf_clean["distance_foret_m"] < 1000])
            if not df_prox.empty:
                df_prox = df_prox.rename(columns={"id_norm": "id_parcelle"})
                df_prox["distance_classe"] = pd.cut(
                    df_prox["distance_foret_m"], bins=[-1, 10, 50, 1000],
                    labels=["<10m", "10-50m", "50-1000m"],
                )
                df_prox.to_excel(writer, sheet_name="Parcelles_Proches_Foret", index=False)
                print(f"      ✅ {len(df_prox)} parcelles proches")

        # --- Parcelles_Intersect_Foret ---
        if "intersection_foret" in gdf_clean.columns:
            df_int = _centroid_cols(gdf_clean[gdf_clean["intersection_foret"] == True])
            if not df_int.empty:
                df_int = df_int.rename(columns={"id_norm": "id_parcelle"})
                cols_int = [c for c in ["id_parcelle", "latitude_centroid", "longitude_centroid",
                                         "nom_foret", "surface_intersection_foret_ha", "surface_calculee_ha"]
                            if c in df_int.columns]
                df_int[cols_int].to_excel(writer, sheet_name="Parcelles_Intersect_Foret", index=False)
                print(f"      ✅ {len(df_int)} parcelles intersectant des forêts")

        # --- Statistiques_Globales ---
        nb_prox = len(gdf_clean[gdf_clean.get("distance_foret_m", pd.Series([])) < 100]) if "distance_foret_m" in gdf_clean.columns else 0
        nb_int  = int((gdf_clean["intersection_foret"] == True).sum()) if "intersection_foret" in gdf_clean.columns else 0

        df_stats = pd.DataFrame({
            "Indicateur": [
                "Date_Generation", "Total_Parcelles_Initiales", "Parcelles_Valides",
                "Parcelles_Supprimees", "Taux_Conformite_%", "Surface_Totale_ha",
                "Total_Producteurs", "Producteurs_Avec_Parcelle", "Producteurs_Sans_Parcelle",
                "Taux_Couverture_%", "Total_Anomalies",
                "Nb_Parcelles_Proches_Foret", "Nb_Parcelles_Intersect_Foret",
            ],
            "Valeur": [
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                len(gdf_clean) + len(gdf_removed),
                len(gdf_clean),
                len(gdf_removed),
                round(len(gdf_clean) / max(len(gdf_clean) + len(gdf_removed), 1) * 100, 1),
                round(gdf_clean["surface_calculee_ha"].sum(), 2) if "surface_calculee_ha" in gdf_clean.columns else 0,
                len(df_prod),
                resultats_croisement.get("nb_producteurs_avec_parcelle", 0),
                resultats_croisement.get("nb_producteurs_sans_parcelle", 0),
                resultats_croisement.get("taux_couverture_producteurs_pct", 0),
                sum(len(v) for v in anomalies_dict.values() if isinstance(v, (pd.DataFrame, gpd.GeoDataFrame))),
                nb_prox, nb_int,
            ],
        })
        df_stats.to_excel(writer, sheet_name="Statistiques_Globales", index=False)

        # --- Synthese_Anomalies ---
        synth = []
        for type_name, df in anomalies_dict.items():
            if isinstance(df, (pd.DataFrame, gpd.GeoDataFrame)) and not df.empty:
                nb_parc = df["id_norm"].nunique() if "id_norm" in df.columns else len(df)
                surface = gdf_clean[gdf_clean["id_norm"].isin(df["id_norm"])]["surface_calculee_ha"].sum() \
                          if "id_norm" in df.columns and "surface_calculee_ha" in gdf_clean.columns else 0
                synth.append({
                    "Type_Anomalie":        type_name.replace("_", " "),
                    "Nb_Anomalies":         len(df),
                    "Nb_Parcelles":         nb_parc,
                    "Surface_Impactee_ha":  round(surface, 2),
                    "Niveau_Risque":        "ÉLEVÉ" if type_name in ["Doublons_geo", "Chevauchements"]
                                            else "MOYEN" if type_name == "Surfaces_incoherentes" else "FAIBLE",
                })
        pd.DataFrame(synth).to_excel(writer, sheet_name="Synthese_Anomalies", index=False)

        # --- Forets_Statistiques ---
        if foret_gdf is not None and not foret_gdf.empty and "geometry" in foret_gdf.columns:
            foret_m = foret_gdf.to_crs(CONFIG["crs_metric"])
            pd.DataFrame({
                "Indicateur": [
                    "Nombre_total_forets", "Surface_totale_ha", "Surface_moyenne_ha",
                    "Surface_min_ha", "Surface_max_ha",
                    "Nb_parcelles_proches_100m", "Nb_parcelles_intersect",
                ],
                "Valeur": [
                    len(foret_gdf),
                    round(foret_m.geometry.area.sum()  / 10_000, 2),
                    round(foret_m.geometry.area.mean() / 10_000, 2),
                    round(foret_m.geometry.area.min()  / 10_000, 2),
                    round(foret_m.geometry.area.max()  / 10_000, 2),
                    nb_prox, nb_int,
                ],
            }).to_excel(writer, sheet_name="Forets_Statistiques", index=False)
            print("      ✅ Statistiques des forêts")

    print(f"\n💾 Données Power BI : {chemin} ({len(writer.sheets)} onglets)")
    return chemin


# ---------------------------------------------------------------------------
# Sauvegarde des fichiers auxiliaires
# ---------------------------------------------------------------------------

def sauvegarder_journal_orphelins(resultats_croisement: dict, resultats_jointure: dict, output_dir: str = "output"):
    os.makedirs(output_dir, exist_ok=True)
    chemin = os.path.join(output_dir, CONFIG["output_journal_orphelins"])

    with pd.ExcelWriter(chemin, engine="openpyxl") as writer:
        if resultats_jointure.get("df_orphelins") is not None and len(resultats_jointure["df_orphelins"]) > 0:
            resultats_jointure["df_orphelins"].to_excel(writer, sheet_name="Plantations_Orphelines", index=False)
        if resultats_jointure.get("df_sans_plant") is not None and len(resultats_jointure["df_sans_plant"]) > 0:
            resultats_jointure["df_sans_plant"].to_excel(writer, sheet_name="Producteurs_Sans_Plantation", index=False)
        psp = resultats_croisement.get("gdf_parcelles_sans_producteur")
        if psp is not None and not psp.empty:
            _drop_geom(psp).to_excel(writer, sheet_name="Parcelles_sans_producteur", index=False)

    print(f"💾 Journal orphelins : {chemin}")
    return chemin


def sauvegarder_jointure_excel(df_jointure, resultats, output_dir: str = "output"):
    os.makedirs(output_dir, exist_ok=True)
    chemin = os.path.join(output_dir, CONFIG["output_jointure_excel"])

    with pd.ExcelWriter(chemin, engine="openpyxl") as writer:
        df_jointure.to_excel(writer, sheet_name="Jointure_Complete", index=False)
        pd.DataFrame([{
            "Total_Producteurs":            resultats["total_producteurs"],
            "Total_Plantations":            resultats["total_plantations"],
            "Producteurs_Avec_Plantations": resultats["producteurs_avec_plantations"],
            "Taux_Couverture_%":            round(resultats["producteurs_avec_plantations"] / max(resultats["total_producteurs"], 1) * 100, 1),
            "Plantations_Orphelines":       resultats["plantations_orphelines"],
            "Producteurs_Sans_Plantation":  resultats["producteurs_sans_plantation"],
            "Date_Generation":              datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }]).to_excel(writer, sheet_name="Resume", index=False)

    print(f"💾 Jointure Excel : {chemin}")
    return chemin


def sauvegarder_croisement_excel(resultats_croisement: dict, output_dir: str = "output"):
    os.makedirs(output_dir, exist_ok=True)
    chemin = os.path.join(output_dir, CONFIG["output_croisement"])

    with pd.ExcelWriter(chemin, engine="openpyxl") as writer:
        pd.DataFrame([{
            "Producteurs_total":                          resultats_croisement["nb_producteurs_total"],
            "Producteurs_avec_parcelle_cartographiee":    resultats_croisement["nb_producteurs_avec_parcelle"],
            "Producteurs_sans_parcelle_cartographiee":    resultats_croisement["nb_producteurs_sans_parcelle"],
            "Taux_couverture_%":                          resultats_croisement["taux_couverture_producteurs_pct"],
            "Parcelles_sans_producteur":                  resultats_croisement["nb_parcelles_sans_producteur"],
            "Ecarts_superficie_detectes":                 resultats_croisement["nb_ecarts_superficie"],
            "Date_Generation":                            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }]).to_excel(writer, sheet_name="Resume", index=False)

        for sheet, key in [("Prod_avec_parcelle", "df_prod_avec_parcelle"),
                            ("Prod_sans_parcelle", "df_prod_sans_parcelle")]:
            df = resultats_croisement.get(key)
            if df is not None and not df.empty:
                df.to_excel(writer, sheet_name=sheet, index=False)

    print(f"💾 Croisement Excel : {chemin}")
    return chemin