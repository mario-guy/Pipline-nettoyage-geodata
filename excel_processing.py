"""
excel_processing.py
Toutes les fonctions de nettoyage et de contrôle qualité sur les données Excel
(doublons, genre, âges, superficies, estimations, rendements, coordonnées,
volume/récolte, valeurs manquantes).
Auteur : Ouehi Benedict Guy-Mario
"""

import re
import numpy as np
import pandas as pd

from config import CONFIG
from utils import find_col, ajouter_anomalie


# ---------------------------------------------------------------------------
# 1. Doublons
# ---------------------------------------------------------------------------

def traiter_doublons_excel(df: pd.DataFrame, colonne_id: str, nom_fichier: str = ""):
    """Détecte et traite les doublons exacts et partiels dans un DataFrame Excel."""
    print(f"\n🔍 ANALYSE DES DOUBLONS — {nom_fichier}")
    df_clean = df.copy()
    journal: list = []

    cols = [c for c in df_clean.columns if c != "ordre"]
    df_str = df_clean[cols].astype(str)
    mask_exact = df_str.duplicated(keep=False)

    if mask_exact.sum() > 0:
        print(f"   ⚠️ {mask_exact.sum()} doublons exacts détectés")
        for idx_g, (_, groupe) in enumerate(df_clean[mask_exact].groupby(cols), 1):
            code = groupe[colonne_id].iloc[0]
            for idx in groupe.index[1:]:
                ajouter_anomalie(journal, idx, code, "Toutes", "Doublon exact",
                                 "Ligne identique", "Supprimée",
                                 f"Doublon exact du groupe {idx_g}")
        df_clean = df_clean.drop_duplicates(subset=cols, keep="first")
        print("   ✅ Doublons exacts supprimés")

    codes_dup = df_clean[df_clean.duplicated(subset=[colonne_id], keep=False)]
    if len(codes_dup) > 0:
        print(f"   ⚠️ {len(codes_dup)} lignes avec codes en double (conservées)")
        for code in codes_dup[colonne_id].unique():
            groupe = df_clean[df_clean[colonne_id] == code]
            if len(groupe) <= 1:
                continue
            for idx in groupe.index:
                ajouter_anomalie(journal, idx, code, colonne_id,
                                 "Doublon partiel conservé", "Ligne en double",
                                 "Conservée - À vérifier manuellement",
                                 f"Code {code} apparaît {len(groupe)} fois")
        print("   ✅ Doublons partiels signalés mais conservés")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 2. Genre
# ---------------------------------------------------------------------------

GENRE_MAPPING = {
    "F": "F", "FEMME": "F", "f": "F", "Femme": "F", "FEMININ": "F",
    "M": "M", "H.": "M", "HOMME": "M", "m": "M", "MASCULIN": "M",
    "MASC": "M", "Masculin": "M", "Homme": "M", "H": "M",
}


def traiter_genre(df: pd.DataFrame):
    """Normalise les valeurs de genre et signale les anomalies."""
    print("\n👤 TRAITEMENT DU GENRE")
    df_clean = df.copy()
    journal: list = []

    col_genre = find_col(df, ["genre", "sexe", "gender"])
    if col_genre is None:
        print("   ⚠️ Colonne genre non trouvée")
        return df_clean, journal

    def standardiser(val):
        if pd.isna(val):
            return None
        return GENRE_MAPPING.get(str(val).strip().upper(), "Non spécifié")

    df_clean["genre_standardise"] = df_clean[col_genre].apply(standardiser)

    mask_corrige = df_clean[col_genre].notna() & (df_clean[col_genre] != df_clean["genre_standardise"])
    for idx in df_clean[mask_corrige].index:
        code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        orig = df_clean.loc[idx, col_genre]
        corr = df_clean.loc[idx, "genre_standardise"]
        ajouter_anomalie(journal, idx, code, col_genre, "Genre non standardisé",
                         orig, f"Corrigé : {orig} → {corr}", "Valeur normalisée")

    mask_manquant = df_clean["genre_standardise"].isna()
    df_clean.loc[mask_manquant, "genre_standardise"] = "Non spécifié"
    for idx in df_clean[mask_manquant].index:
        code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        ajouter_anomalie(journal, idx, code, col_genre, "Genre manquant",
                         "NaN", 'Ajouté : "Non spécifié"', "Genre manquant")

    if mask_corrige.sum() > 0:
        print(f"   ⚠️ {mask_corrige.sum()} valeurs corrigées")

    df_clean[col_genre] = df_clean["genre_standardise"]
    df_clean = df_clean.drop(columns=["genre_standardise"])
    return df_clean, journal


# ---------------------------------------------------------------------------
# 3. Années de naissance
# ---------------------------------------------------------------------------

def corriger_annees_naissance(df: pd.DataFrame, annee_reference: int = None):
    """Corrige les années de naissance hors plage [ref-100 ; ref-18]."""
    if annee_reference is None:
        annee_reference = CONFIG["annee_reference"]
    print(f"\n🔧 CORRECTION DES ANNÉES DE NAISSANCE (Réf : {annee_reference})")
    df_clean = df.copy()
    journal: list = []

    col = find_col(df, ["annee_naissance", "naissance", "birth"])
    if col is None:
        print("   ⚠️ Colonne année de naissance non trouvée")
        return df_clean, journal

    df_clean[col] = pd.to_numeric(df_clean[col], errors="coerce")
    df_clean["age"] = annee_reference - df_clean[col]

    def _corriger(mask, nouvelle_annee, label, raison):
        count = mask.sum()
        if count == 0:
            return
        for idx in df_clean[mask].index:
            code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
            orig = df_clean.loc[idx, col]
            df_clean.loc[idx, col] = nouvelle_annee
            ajouter_anomalie(journal, idx, code, col, label,
                             f"{orig:.0f}", f"Corrigée à {nouvelle_annee:.0f}", raison)
        print(f"   {label} : {count} ligne(s) corrigée(s)")

    _corriger((df_clean["age"] < 18)  & df_clean[col].notna(),
              annee_reference - 18,  "Mineur",            f"Âge < 18 → {annee_reference}-18")
    _corriger((df_clean["age"] > 100) & df_clean[col].notna(),
              annee_reference - 100, "Âge > 100 ans",     f"Âge > 100 → {annee_reference}-100")
    _corriger((df_clean[col] > annee_reference) & df_clean[col].notna(),
              annee_reference - 50,  "Année dans le futur", f"Année > {annee_reference} → -50")

    df_clean["age"] = annee_reference - df_clean[col]
    return df_clean, journal


# ---------------------------------------------------------------------------
# 4. Superficies
# ---------------------------------------------------------------------------

def traiter_superficies_excel(df: pd.DataFrame):
    """Convertit les superficies en m² → ha et détecte cacao > total."""
    print("\n📐 TRAITEMENT DES SUPERFICIES")
    df_clean = df.copy()
    journal: list = []

    col_total = find_col(df, ["superficie_totale", "superficie_totale_de_l_exploitation", "total"])
    col_cacao = find_col(df, ["superficie_cacao", "superficie_cacao_totale", "cacao"])
    if col_total is None or col_cacao is None:
        print("   ⚠️ Colonnes de superficies non trouvées")
        return df_clean, journal

    for col in [col_total, col_cacao]:
        df_clean[col] = pd.to_numeric(
            df_clean[col].astype(str).str.replace(",", ".").str.replace(" ", ""), errors="coerce"
        )

    for col, nom in [(col_total, "Totale"), (col_cacao, "Cacao")]:
        mask = (df_clean[col] > 10_000) & df_clean[col].notna()
        for idx in df_clean[mask].index:
            code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
            orig = df_clean.loc[idx, col]
            nouv = orig / 10_000
            df_clean.loc[idx, col] = nouv
            ajouter_anomalie(journal, idx, code, col, "Conversion m² → ha",
                             f"{orig:.0f}", f"Corrigée à {nouv:.2f} ha", "Valeur > 10 000")
        if mask.sum() > 0:
            print(f"   ✅ {mask.sum()} conversions m² → ha ({nom})")

    mask_sup = (df_clean[col_cacao] > df_clean[col_total]) & df_clean[col_total].notna()
    df_clean["anomalie_superficie"] = "OK"
    if mask_sup.sum() > 0:
        df_clean.loc[mask_sup, "anomalie_superficie"] = "Cacao > Total"
        for idx in df_clean[mask_sup].index:
            code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
            c = df_clean.loc[idx, col_cacao]
            t = df_clean.loc[idx, col_total]
            ajouter_anomalie(journal, idx, code, f"{col_cacao} vs {col_total}",
                             "Cacao > Total", f"Cacao={c:.2f}ha, Total={t:.2f}ha",
                             "Signalée - À corriger manuellement", "Superficie cacao > totale")
        print(f"   ⚠️ {mask_sup.sum()} anomalies : cacao > total")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 5. Estimations
# ---------------------------------------------------------------------------

def traiter_estimations(df: pd.DataFrame):
    """Corrige les estimations négatives et signale les nulles."""
    print("\n📊 TRAITEMENT DES ESTIMATIONS")
    df_clean = df.copy()
    journal: list = []

    col = find_col(df, ["estimation_totale", "estimation", "estimation_totale_kg"])
    if col is None:
        print("   ⚠️ Colonne estimation non trouvée")
        return df_clean, journal

    df_clean[col] = pd.to_numeric(
        df_clean[col].astype(str).str.replace(",", ".").str.replace(" ", ""), errors="coerce"
    )

    mask_neg = (df_clean[col] < 0) & df_clean[col].notna()
    for idx in df_clean[mask_neg].index:
        code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        orig = df_clean.loc[idx, col]
        nouv = abs(orig)
        df_clean.loc[idx, col] = nouv
        ajouter_anomalie(journal, idx, code, col, "Estimation négative",
                         f"{orig:.0f} kg", f"Corrigée à {nouv:.0f} kg", "Valeur absolue")
    if mask_neg.sum() > 0:
        print(f"   ✅ {mask_neg.sum()} estimations négatives corrigées")

    mask_zero = (df_clean[col] == 0) & df_clean[col].notna()
    for idx in df_clean[mask_zero].index:
        code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        ajouter_anomalie(journal, idx, code, col, "Estimation nulle",
                         "0 kg", "Signalée - À vérifier",
                         "Estimation = 0, possible plantation nouvelle")
    if mask_zero.sum() > 0:
        print(f"   ℹ️ {mask_zero.sum()} estimations nulles signalées")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 6. Cohérence estimation / rendement
# ---------------------------------------------------------------------------

def verifier_estimation_rendement_excel(df: pd.DataFrame, tolerance: float = None):
    """Vérifie que estimation ≈ superficie × rendement (tolérance en %)."""
    if tolerance is None:
        tolerance = CONFIG["seuil_ecart_surface"]
    print(f"\n🔍 CONTRÔLE : ESTIMATION = SUPERFICIE × RENDEMENT (Tolérance {tolerance}%)")
    df_clean = df.copy()
    journal: list = []

    col_sup  = find_col(df, ["superficie_cacao", "superficie_cacao_totale", "cacao"])
    col_rend = find_col(df, ["rendement", "rendement_kg_ha"])
    col_est  = find_col(df, ["estimation", "estimation_totale_kg"])
    if None in (col_sup, col_rend, col_est):
        print("   ⚠️ Colonnes nécessaires non trouvées")
        return df_clean, journal

    for col in [col_sup, col_rend, col_est]:
        df_clean[col] = pd.to_numeric(df_clean[col], errors="coerce")

    mask_calc = df_clean[col_sup].notna() & df_clean[col_rend].notna()
    df_clean["estimation_theorique"] = np.nan
    df_clean.loc[mask_calc, "estimation_theorique"] = (
        df_clean.loc[mask_calc, col_sup] * df_clean.loc[mask_calc, col_rend]
    )

    mask_comp = mask_calc & df_clean[col_est].notna()
    df_clean["ecart_%"] = np.nan
    df_clean.loc[mask_comp, "ecart_%"] = (
        (df_clean.loc[mask_comp, col_est] - df_clean.loc[mask_comp, "estimation_theorique"])
        / df_clean.loc[mask_comp, "estimation_theorique"] * 100
    )

    mask_anom = (df_clean["ecart_%"].abs() > tolerance) & mask_comp
    if mask_anom.sum() > 0:
        df_clean["statut_estimation"] = "OK"
        df_clean.loc[mask_anom, "statut_estimation"] = "ANOMALIE"
        for idx in df_clean[mask_anom].index:
            code = df_clean.loc[idx, "code_plantation_norm"] if "code_plantation_norm" in df_clean.columns else "Inconnu"
            est  = df_clean.loc[idx, col_est]
            theo = df_clean.loc[idx, "estimation_theorique"]
            eca  = df_clean.loc[idx, "ecart_%"]
            ajouter_anomalie(journal, idx, code, col_est, f"Écart > {tolerance}%",
                             f"Estimation={est:.0f}kg, Théorique={theo:.0f}kg",
                             "Signalée - À vérifier", f"Écart de {eca:.1f}%")
        print(f"   ⚠️ {mask_anom.sum()} anomalies détectées")
    else:
        print("   ✅ Aucune anomalie détectée")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 7. Volume / Récolte
# ---------------------------------------------------------------------------

def detecter_incoherences_volume_recolte(df: pd.DataFrame):
    """Détecte et corrige les incohérences entre volume livré et récolte totale."""
    print("\n🔍 DÉTECTION : VOLUME LIVRÉ ≤ RÉCOLTE")
    df_clean = df.copy()
    journal: list = []

    col_recolte = find_col(df_clean, [
        "recolte_totale_24_25", "recolte_totale_24-25", "recolte_totale_24_25_kg",
        "recolte_24_25", "recolte_24-25", "recolte_totale",
    ])
    col_volume = find_col(df_clean, [
        "volume_livre_a_la_coop_24_25", "volume_livre_coop_24_25",
        "volume_livre_24_25", "volume_livre_coop_24-25", "volume_24_25", "volume_livre",
    ])
    if col_recolte is None or col_volume is None:
        print("   ⚠️ Colonnes requises non trouvées")
        return df_clean, journal

    df_clean[col_recolte] = pd.to_numeric(df_clean[col_recolte], errors="coerce")
    df_clean[col_volume]  = pd.to_numeric(df_clean[col_volume],  errors="coerce")

    # Volume > Récolte
    mask_inc = (df_clean[col_volume] > df_clean[col_recolte]) & df_clean[col_recolte].notna()
    for idx in df_clean[mask_inc].index:
        code    = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        volume  = df_clean.loc[idx, col_volume]
        recolte = df_clean.loc[idx, col_recolte]
        if volume > recolte * 1.5:
            df_clean.loc[idx, [col_recolte, col_volume]] = df_clean.loc[idx, [col_volume, col_recolte]].values
            action = "Corrigée - Inversion"
            just   = f"Volume ({volume:.0f}kg) > 1.5×Récolte ({recolte:.0f}kg), inversion probable"
        else:
            df_clean.loc[idx, col_volume] = recolte
            action = "Corrigée - Ajustement"
            just   = f"Volume ({volume:.0f}kg) ajusté à {recolte:.0f}kg"
        ajouter_anomalie(journal, idx, code, f"{col_volume} vs {col_recolte}",
                         "Volume > Récolte", f"Volume={volume:.0f}kg, Récolte={recolte:.0f}kg",
                         action, just)
    if mask_inc.sum() > 0:
        print(f"   ✅ {mask_inc.sum()} incohérences corrigées")

    # Volume = 0 malgré récolte > 0
    mask_zero = (df_clean[col_volume] == 0) & (df_clean[col_recolte] > 0) & df_clean[col_recolte].notna()
    for idx in df_clean[mask_zero].index:
        code    = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        recolte = df_clean.loc[idx, col_recolte]
        ajouter_anomalie(journal, idx, code, col_volume, "Non-livraison",
                         f"0 kg (Récolte : {recolte:.0f} kg)",
                         "Signalée - À vérifier", "Volume livré = 0 malgré une récolte positive")
    if mask_zero.sum() > 0:
        print(f"   ℹ️ {mask_zero.sum()} non-livraisons signalées")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 8. Rendements
# ---------------------------------------------------------------------------

def traiter_rendements(df: pd.DataFrame, seuil: int = None):
    """Traite les rendements : élevés, faibles, nuls et manquants."""
    if seuil is None:
        seuil = CONFIG["seuil_rendement_max"]
    print(f"\n🌾 TRAITEMENT DES RENDEMENTS (seuil max : {seuil} kg/ha)")
    df_clean = df.copy()
    journal: list = []

    col_rend = find_col(df, ["rendement", "rendement_kg_ha"])
    col_sup  = find_col(df, ["superficie_cacao", "superficie_cacao_totale", "cacao"])
    col_est  = find_col(df, ["estimation", "estimation_totale_kg"])

    if col_rend is None:
        print("   ⚠️ Colonne rendement non trouvée")
        return df_clean, journal

    df_clean[col_rend] = pd.to_numeric(
        df_clean[col_rend].astype(str).str.replace(",", ".").str.replace(" ", ""), errors="coerce"
    )
    # Cast défensif : évite un TypeError pandas si la colonne est inférée en int64
    # (impossible d'y écrire ensuite une valeur recalculée en float, ex: théorique = est/sup)
    df_clean[col_rend] = df_clean[col_rend].astype(float)

    # --- Rendement élevé ---
    mask_haut = (df_clean[col_rend] > seuil) & df_clean[col_rend].notna()
    for idx in df_clean[mask_haut].index:
        code  = df_clean.loc[idx, "code_plantation_norm"] if "code_plantation_norm" in df_clean.columns else "Inconnu"
        valeur = df_clean.loc[idx, col_rend]
        action, justification, type_anom = "Signalé - À vérifier", f"Rendement > {seuil} kg/ha", "Rendement > seuil"

        if col_sup and col_est:
            sup = df_clean.loc[idx, col_sup]
            est = df_clean.loc[idx, col_est]
            if pd.notna(sup) and sup > 0 and pd.notna(est) and est > 0:
                rend_theo = est / sup
                if pd.notna(rend_theo) and rend_theo > 0:
                    ecart = abs(valeur - rend_theo) / rend_theo * 100
                    if ecart > 50:
                        df_clean.loc[idx, col_rend] = rend_theo
                        action = f"Recalculé à {rend_theo:.0f} kg/ha"
                        justification = f"Déclaré={valeur:.0f} vs théorique={rend_theo:.0f} (écart {ecart:.0f}%)"
                        type_anom = "Rendement > seuil - Recalculé"
                    else:
                        justification = f"Cohérent avec estimation (écart {ecart:.0f}%)"

        ajouter_anomalie(journal, idx, code, col_rend, type_anom,
                         f"{valeur:.0f} kg/ha", action, justification)

    if mask_haut.sum() > 0:
        print(f"   ⚠️ {mask_haut.sum()} rendements > {seuil} kg/ha")

    # --- Rendement faible ---
    mask_bas = (df_clean[col_rend] < 100) & (df_clean[col_rend] > 0) & df_clean[col_rend].notna()
    for idx in df_clean[mask_bas].index:
        code  = df_clean.loc[idx, "code_plantation_norm"] if "code_plantation_norm" in df_clean.columns else "Inconnu"
        valeur = df_clean.loc[idx, col_rend]
        ajouter_anomalie(journal, idx, code, col_rend, "Rendement < 100 kg/ha",
                         f"{valeur:.0f} kg/ha", "Signalé - À vérifier", "Rendement très faible")
    if mask_bas.sum() > 0:
        print(f"   ⚠️ {mask_bas.sum()} rendements < 100 kg/ha")

    # --- Rendement nul ---
    mask_zero = (df_clean[col_rend] == 0) & df_clean[col_rend].notna()
    for idx in df_clean[mask_zero].index:
        code = df_clean.loc[idx, "code_plantation_norm"] if "code_plantation_norm" in df_clean.columns else "Inconnu"
        ajouter_anomalie(journal, idx, code, col_rend, "Rendement nul",
                         "0 kg/ha", "Signalé - À vérifier", "Possible plantation nouvelle")
    if mask_zero.sum() > 0:
        print(f"   ⚠️ {mask_zero.sum()} rendements nuls")

    # --- Rendement manquant → recalcul si possible ---
    mask_nan = df_clean[col_rend].isna()
    if mask_nan.sum() > 0:
        print(f"   ℹ️ {mask_nan.sum()} rendements manquants")
        if col_sup and col_est:
            for idx in df_clean[mask_nan].index:
                code = df_clean.loc[idx, "code_plantation_norm"] if "code_plantation_norm" in df_clean.columns else "Inconnu"
                sup  = df_clean.loc[idx, col_sup]
                est  = df_clean.loc[idx, col_est]
                if pd.notna(sup) and sup > 0 and pd.notna(est) and est > 0:
                    nouv = est / sup
                    df_clean.loc[idx, col_rend] = nouv
                    ajouter_anomalie(journal, idx, code, col_rend, "Rendement manquant",
                                     "NaN", f"Calculé à {nouv:.0f} kg/ha",
                                     "Calculé depuis estimation / superficie")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 9. Coordonnées
# ---------------------------------------------------------------------------

CI_LIMITS = {"lat_min": 4.0, "lat_max": 10.5, "lon_min": -8.5, "lon_max": -2.5}


def traiter_coordonnees_complet(df: pd.DataFrame):
    """Nettoie les coordonnées, supprime les manquantes et corrige les inversions."""
    print("\n📍 TRAITEMENT DES COORDONNÉES")
    df_clean = df.copy()
    journal: list = []

    col_lat = find_col(df, ["latitude"])
    col_lon = find_col(df, ["longitude"])
    if col_lat is None or col_lon is None:
        print("   ⚠️ Colonnes de coordonnées non trouvées")
        return df_clean, journal

    def _nettoyer(v):
        if pd.isna(v):
            return np.nan
        v = re.sub(r"[^0-9.\-]", "", str(v).replace(",", ".").replace(" ", ""))
        try:
            return float(v)
        except ValueError:
            return np.nan

    df_clean[col_lat] = df_clean[col_lat].apply(_nettoyer)
    df_clean[col_lon] = df_clean[col_lon].apply(_nettoyer)

    # Suppression des lignes sans coordonnées
    mask_nan = df_clean[col_lat].isna() | df_clean[col_lon].isna()
    for idx in df_clean[mask_nan].index:
        code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        ajouter_anomalie(journal, idx, code, f"{col_lat}, {col_lon}",
                         "Coordonnées manquantes",
                         f"Lat={df_clean.loc[idx, col_lat]}, Lon={df_clean.loc[idx, col_lon]}",
                         "Ligne supprimée", "Coordonnées absentes")
    df_clean = df_clean[~mask_nan].copy()
    if mask_nan.sum() > 0:
        print(f"   🗑️ {mask_nan.sum()} lignes supprimées (coordonnées manquantes)")

    # Détection et correction des inversions lat/lon
    def _est_inverse(lat, lon):
        return (CI_LIMITS["lon_min"] <= lat <= CI_LIMITS["lon_max"] and
                CI_LIMITS["lat_min"] <= lon <= CI_LIMITS["lat_max"])

    mask_inv = df_clean.apply(lambda r: _est_inverse(r[col_lat], r[col_lon]), axis=1)
    for idx in df_clean[mask_inv].index:
        code = df_clean.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_clean.columns else "Inconnu"
        lat  = df_clean.loc[idx, col_lat]
        lon  = df_clean.loc[idx, col_lon]
        df_clean.loc[idx, col_lat] = lon
        df_clean.loc[idx, col_lon] = lat
        ajouter_anomalie(journal, idx, code, f"{col_lat}, {col_lon}",
                         "Inversion latitude/longitude",
                         f"Lat={lat:.6f}, Lon={lon:.6f}",
                         f"Corrigée : Lat={lon:.6f}, Lon={lat:.6f}",
                         "Latitude et longitude inversées")
    if mask_inv.sum() > 0:
        print(f"   🔄 {mask_inv.sum()} inversions corrigées")

    return df_clean, journal


# ---------------------------------------------------------------------------
# 10. Valeurs manquantes
# ---------------------------------------------------------------------------

def detecter_valeurs_manquantes(df_prod: pd.DataFrame, df_plant: pd.DataFrame) -> list:
    """Signale les valeurs manquantes dans les colonnes critiques des deux DataFrames."""
    print("\n🔍 DÉTECTION DES VALEURS MANQUANTES")
    journal: list = []

    cols_prod = {
        "code_producteur_norm": "Code Producteur",
        "genre": "Genre",
        "annee_naissance": "Année de Naissance",
        "superficie_totale": "Superficie Totale",
        "superficie_cacao": "Superficie Cacao",
    }
    cols_plant = {
        "code_plantation_norm": "Code Plantation",
        "code_producteur_norm": "Code Producteur",
        "superficie_cacao": "Superficie Cacao (Ha)",
        "rendement": "Rendement (kg/ha)",
        "estimation": "Estimation (kg)",
        "latitude": "Latitude",
        "longitude": "Longitude",
    }

    for col, nom in cols_prod.items():
        col_r = find_col(df_prod, [col])
        if col_r:
            for idx in df_prod[df_prod[col_r].isna()].index:
                code = df_prod.loc[idx, "code_producteur_norm"] if "code_producteur_norm" in df_prod.columns else "Inconnu"
                ajouter_anomalie(journal, idx, code, col_r,
                                 f"Valeur manquante - {nom}", "NaN",
                                 "Signalé - À vérifier", f"Colonne {nom} absente")

    for col, nom in cols_plant.items():
        col_r = find_col(df_plant, [col])
        if col_r:
            for idx in df_plant[df_plant[col_r].isna()].index:
                code = df_plant.loc[idx, "code_plantation_norm"] if "code_plantation_norm" in df_plant.columns else "Inconnu"
                ajouter_anomalie(journal, idx, code, col_r,
                                 f"Valeur manquante - {nom}", "NaN",
                                 "Signalé - À vérifier", f"Colonne {nom} absente")

    print(f"   {len(journal)} valeurs manquantes détectées")
    return journal
