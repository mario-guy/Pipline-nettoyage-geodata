"""
anomalies_ui.py
Composant Streamlit réutilisable pour la revue par lot des anomalies
(recherche + pagination + sélection multiple + action groupée + persistance).
"""

import pandas as pd
import streamlit as st

import persistence
from style import badge, champ_recherche, paginer

DECISION_LABELS = {
    "GARDER": "✅ Conservé",
    "SUPPRIMER": "🗑️ Supprimé",
    "VERIFIE": "🔍 Vérifié",
    "CORRIGE": "✏️ Corrigé",
}

SEVERITE_BADGE = {
    "critique": ("danger", "🔴 Critique"),
    "attention": ("attention", "🟠 À surveiller"),
    "info": ("info", "🔵 Information"),
}

SEUIL_PAGINATION = 20  # au-delà de ce nombre de lignes, la pagination s'active


def reviewer_anomalies(df, type_anomalie: str, key_col: str, colonnes: list,
                        titre: str, aide: str = None, severite: str = None):
    """
    Affiche un tableau d'anomalies avec recherche, pagination, sélection par lot et
    actions groupées. Les décisions sont sauvegardées via `persistence`
    (clé = valeur de key_col).
    """
    if titre:
        entete_html = f'<span style="font-weight:700; font-size:1.02rem;">{titre}</span>'
        if severite and severite in SEVERITE_BADGE:
            kind, label = SEVERITE_BADGE[severite]
            entete_html += "&nbsp;&nbsp;" + badge(label, kind)
        st.markdown(entete_html, unsafe_allow_html=True)
    if aide:
        st.caption(aide)

    if df is None or len(df) == 0:
        st.markdown(badge("✅ Aucune anomalie détectée dans cette catégorie", "succes"),
                    unsafe_allow_html=True)
        st.write("")
        return

    df = df.copy()
    if hasattr(df, "drop") and "geometry" in getattr(df, "columns", []):
        df = df.drop(columns=["geometry"])

    if key_col not in df.columns:
        df[key_col] = df.index.astype(str)
    df["_cle"] = df[key_col].astype(str)

    decisions = persistence.decisions_dict(type_anomalie)
    df["Décision enregistrée"] = df["_cle"].map(decisions).map(DECISION_LABELS).fillna("—")

    colonnes_existantes = [c for c in colonnes if c in df.columns]

    # --- Indicateur de progression (calculé sur l'ensemble, avant filtrage) ---
    nb_deja_traitees = int((df["_cle"].isin(decisions.keys())).sum())
    nb_total = len(df)
    pct = int(round(nb_deja_traitees / nb_total * 100)) if nb_total else 0
    st.progress(pct / 100 if pct else 0.0,
                text=f"{nb_deja_traitees} / {nb_total} anomalie(s) traitée(s) ({pct}%)")

    # --- Recherche ---
    if nb_total > 5:
        df_filtre = champ_recherche(df, colonnes_existantes + [key_col], cle=type_anomalie,
                                     placeholder=f"Rechercher parmi {nb_total} ligne(s)...")
        if len(df_filtre) != nb_total:
            st.caption(f"🔎 {len(df_filtre)} résultat(s) sur {nb_total}")
    else:
        df_filtre = df

    # --- Pagination (au-delà d'un certain volume) ---
    if len(df_filtre) > SEUIL_PAGINATION:
        df_page = paginer(df_filtre, cle=type_anomalie, taille_page=SEUIL_PAGINATION)
    else:
        df_page = df_filtre

    df_page.insert(0, "Sélectionner", False)
    cols_affichees = ["Sélectionner"] + colonnes_existantes + ["Décision enregistrée"]

    edited = st.data_editor(
        df_page[cols_affichees],
        width="stretch",
        hide_index=True,
        key=f"editor_{type_anomalie}",
        disabled=colonnes_existantes + ["Décision enregistrée"],
        column_config={"Sélectionner": st.column_config.CheckboxColumn(required=True)},
    )

    selected_mask = edited["Sélectionner"] == True
    selected_idx = edited[selected_mask].index
    selected_keys = df_page.loc[selected_idx, "_cle"].tolist()

    st.caption(f"🖱️ {len(selected_keys)} ligne(s) sélectionnée(s) sur cette page")

    commentaire = st.text_input("💬 Commentaire (optionnel, appliqué à la sélection)",
                                 key=f"comment_{type_anomalie}")

    b1, b2, b3, b4 = st.columns(4)
    if b1.button("✅ Conserver", key=f"garder_{type_anomalie}",
                 disabled=not selected_keys, width="stretch"):
        n = persistence.enregistrer_decisions(selected_keys, type_anomalie, "GARDER", commentaire)
        st.success(f"{n} ligne(s) marquée(s) 'Conservé'.")
        st.rerun()

    if b2.button("🗑️ Supprimer", key=f"suppr_{type_anomalie}",
                 disabled=not selected_keys, width="stretch"):
        n = persistence.enregistrer_decisions(selected_keys, type_anomalie, "SUPPRIMER", commentaire)
        st.success(f"{n} ligne(s) marquée(s) 'Supprimé'.")
        st.rerun()

    if b3.button("🔍 Marquer vérifié", key=f"verif_{type_anomalie}",
                 disabled=not selected_keys, width="stretch"):
        n = persistence.enregistrer_decisions(selected_keys, type_anomalie, "VERIFIE", commentaire)
        st.success(f"{n} ligne(s) marquée(s) 'Vérifié'.")
        st.rerun()

    if b4.button("↩️ Annuler", key=f"annule_{type_anomalie}",
                 disabled=not selected_keys, width="stretch"):
        for k in selected_keys:
            persistence.supprimer_decision(k, type_anomalie)
        st.success(f"{len(selected_keys)} décision(s) annulée(s).")
        st.rerun()
    st.write("")


def reviewer_journal(journal: list, type_anomalie: str, titre: str, aide: str = None,
                      severite: str = None):
    """Revue par lot pour les entrées de journal (listes de dict produites par ajouter_anomalie)."""
    if not journal:
        if titre:
            st.markdown(f'<span style="font-weight:700; font-size:1.02rem;">{titre}</span>',
                        unsafe_allow_html=True)
        st.markdown(badge("✅ Aucune anomalie détectée dans cette catégorie", "succes"),
                    unsafe_allow_html=True)
        st.write("")
        return

    df = pd.DataFrame(journal)
    colonnes = ["ID", "Ligne", "Code_Producteur", "Colonne", "Type_Anomalie",
                "Valeur_Originale", "Action", "Justification"]
    reviewer_anomalies(df, type_anomalie, key_col="ID", colonnes=colonnes,
                        titre=titre, aide=aide, severite=severite)
