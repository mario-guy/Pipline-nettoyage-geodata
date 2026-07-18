"""
utils.py
Fonctions utilitaires partagées par tous les modules.
Auteur : Ouehi Benedict Guy-Mario
"""

import re
import unicodedata
from datetime import datetime
import pandas as pd
import numpy as np


def clean_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise les noms de colonnes en snake_case sans accents."""
    df.columns = (
        df.columns.astype(str)
        .map(lambda x: unicodedata.normalize("NFKD", x).encode("ASCII", "ignore").decode("utf-8"))
        .map(lambda x: re.sub(r"[^0-9a-zA-Z]+", "_", x.lower()).strip("_"))
    )
    return df


def find_col(df: pd.DataFrame, keywords: list) -> str | None:
    """Recherche la première colonne contenant l'un des mots-clés (insensible à la casse)."""
    for col in df.columns:
        for k in keywords:
            if k.lower() in col.lower():
                return col
    return None


def normaliser_id(valeur) -> str | None:
    """Normalise un identifiant de producteur."""
    if pd.isna(valeur):
        return None
    id_str = str(valeur).strip()
    if not id_str or id_str == "nan":
        return None
    if id_str.isdigit():
        return id_str
    for prefix in ["FT/", "084-"]:
        if prefix in id_str:
            id_str = id_str.split(prefix)[-1]
    if "-P" in id_str:
        id_str = id_str.split("-P")[0]
    return id_str if id_str.isdigit() else id_str


def ajouter_anomalie(
    journal: list,
    ligne: int,
    code,
    colonne: str,
    type_anomalie: str,
    valeur_originale,
    action: str,
    justification: str,
) -> None:
    """Ajoute une entrée structurée dans le journal des anomalies."""
    journal.append(
        {
            "ID": len(journal) + 1,
            "Ligne": ligne,
            "Code_Producteur": str(code),
            "Colonne": colonne,
            "Type_Anomalie": type_anomalie,
            "Valeur_Originale": str(valeur_originale)[:200],
            "Action": action,
            "Justification": justification,
            "Date_Traitement": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    )
