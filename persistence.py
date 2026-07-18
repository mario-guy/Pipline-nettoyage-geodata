"""
persistence.py
Persistance légère (SQLite) des décisions manuelles prises sur les anomalies,
afin qu'elles survivent entre deux sessions de l'application Streamlit.
Auteur : Assistant (extension de l'outil QC)
"""

import os
import sqlite3
from datetime import datetime

import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "output", "decisions.db")


def _connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS decisions (
            cle          TEXT NOT NULL,
            type_anomalie TEXT NOT NULL,
            decision     TEXT NOT NULL,
            commentaire  TEXT,
            utilisateur  TEXT,
            horodatage   TEXT NOT NULL,
            PRIMARY KEY (cle, type_anomalie)
        )
        """
    )
    conn.commit()
    return conn


def enregistrer_decisions(cles: list, type_anomalie: str, decision: str,
                           commentaire: str = "", utilisateur: str = "utilisateur"):
    """Enregistre (ou met à jour) une décision manuelle pour une liste de clés."""
    if not cles:
        return 0
    conn = _connect()
    horodatage = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.executemany(
        """
        INSERT INTO decisions (cle, type_anomalie, decision, commentaire, utilisateur, horodatage)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(cle, type_anomalie) DO UPDATE SET
            decision=excluded.decision,
            commentaire=excluded.commentaire,
            utilisateur=excluded.utilisateur,
            horodatage=excluded.horodatage
        """,
        [(str(c), type_anomalie, decision, commentaire, utilisateur, horodatage) for c in cles],
    )
    conn.commit()
    n = len(cles)
    conn.close()
    return n


def charger_decisions(type_anomalie: str = None) -> pd.DataFrame:
    """Charge toutes les décisions (ou celles d'un type donné)."""
    conn = _connect()
    if type_anomalie:
        df = pd.read_sql_query(
            "SELECT * FROM decisions WHERE type_anomalie = ? ORDER BY horodatage DESC",
            conn, params=(type_anomalie,),
        )
    else:
        df = pd.read_sql_query("SELECT * FROM decisions ORDER BY horodatage DESC", conn)
    conn.close()
    return df


def supprimer_decision(cle: str, type_anomalie: str):
    conn = _connect()
    conn.execute("DELETE FROM decisions WHERE cle = ? AND type_anomalie = ?", (str(cle), type_anomalie))
    conn.commit()
    conn.close()


def reinitialiser_toutes_decisions():
    conn = _connect()
    conn.execute("DELETE FROM decisions")
    conn.commit()
    conn.close()


def decisions_dict(type_anomalie: str) -> dict:
    """Retourne {cle: decision} pour un type d'anomalie donné, pour application rapide."""
    df = charger_decisions(type_anomalie)
    if df.empty:
        return {}
    return dict(zip(df["cle"].astype(str), df["decision"]))
