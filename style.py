"""
style.py — Design system de l'application.

Centralise tout le langage visuel (couleurs, typographie, animations, composants)
pour garantir une identité cohérente sur l'ensemble des pages.

Notes d'ingénierie (important pour la maintenance) :
- Streamlit régénère le script complet à chaque interaction : les animations sont donc
  volontairement courtes (250-450ms) pour rester élégantes sans devenir agaçantes à
  chaque re-render.
- Le tableau `st.dataframe` / `st.data_editor` s'exécute dans un composant interne
  (grille "glide-data-grid") dont le DOM n'est pas stylable depuis ce fichier : le tri
  par colonne est natif (clic sur l'en-tête), mais la recherche/pagination sont donc
  réimplémentées ici en Python (fonctions `champ_recherche` / `paginer`) plutôt qu'en CSS.
- Toutes les animations utilisent `transform`/`opacity` (compositing GPU) pour rester
  légères, conformément aux bonnes pratiques de performance UI.
"""

import math

import pandas as pd
import streamlit as st

# =============================================================================
# 1. PALETTE & TOKENS
# =============================================================================
COULEURS = {
    "primaire":        "#1B7A3D",
    "primaire_fonce":  "#12522A",
    "primaire_clair":  "#E6F4EA",
    "accent":          "#8C5A2B",
    "succes":          "#1B7A3D",
    "attention":       "#B8720A",
    "danger":          "#C1352B",
    "info":            "#1565C0",
    "neutre":          "#5C6B73",
    "texte":           "#151B18",
    "fond_page":       "#F6F8F6",
    "bordure":         "#E4E9E5",
}

_CSS_INJECTEE = "_qc_style_injectee_v2"


# =============================================================================
# 2. INJECTION CSS GLOBALE
# =============================================================================
def injecter_css():
    """Injecte le design system une seule fois par session (évite le clignotement)."""
    if st.session_state.get(_CSS_INJECTEE):
        return
    st.session_state[_CSS_INJECTEE] = True

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');

        :root {{
            --qc-primaire: {COULEURS['primaire']};
            --qc-primaire-fonce: {COULEURS['primaire_fonce']};
            --qc-accent: {COULEURS['accent']};
            --qc-succes: {COULEURS['succes']};
            --qc-attention: {COULEURS['attention']};
            --qc-danger: {COULEURS['danger']};
            --qc-info: {COULEURS['info']};
            --qc-neutre: {COULEURS['neutre']};
            --qc-bordure: {COULEURS['bordure']};
            --qc-radius: 14px;
            --qc-radius-sm: 9px;
            --qc-ombre: 0 1px 2px rgba(15, 23, 20, 0.04), 0 4px 16px rgba(15, 23, 20, 0.06);
            --qc-ombre-hover: 0 4px 10px rgba(15, 23, 20, 0.07), 0 10px 28px rgba(15, 23, 20, 0.10);
            --qc-duree: 220ms;
            --qc-ease: cubic-bezier(0.22, 1, 0.36, 1);
        }}

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        code, .stCodeBlock, .qc-mono {{ font-family: 'JetBrains Mono', monospace; }}

        /* Respecte la préférence utilisateur "réduire les animations" (accessibilité) */
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{ animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; }}
        }}

        /* ---------------------------------------------------------------------
           Mise en page générale
        --------------------------------------------------------------------- */
        .stApp {{ background: {COULEURS['fond_page']}; }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 3rem;
            max-width: 1320px;
        }}
        footer {{ visibility: hidden; }}

        /* ---------------------------------------------------------------------
           Animations
        --------------------------------------------------------------------- */
        @keyframes qc-fade-up {{
            from {{ opacity: 0; transform: translateY(8px); }}
            to   {{ opacity: 1; transform: translateY(0); }}
        }}
        @keyframes qc-fade-in {{
            from {{ opacity: 0; }} to {{ opacity: 1; }}
        }}
        @keyframes qc-shimmer {{
            0%   {{ background-position: 200% 0; }}
            100% {{ background-position: -200% 0; }}
        }}
        .qc-anim {{ animation: qc-fade-up 420ms var(--qc-ease) both; }}

        /* ---------------------------------------------------------------------
           En-tête de page (glassmorphism léger)
        --------------------------------------------------------------------- */
        .qc-header {{
            position: relative;
            display: flex;
            align-items: center;
            gap: 1rem;
            background: linear-gradient(120deg, var(--qc-primaire) 0%, var(--qc-primaire-fonce) 100%);
            padding: 1.5rem 1.9rem;
            border-radius: var(--qc-radius);
            margin-bottom: 1.7rem;
            box-shadow: var(--qc-ombre-hover);
            overflow: hidden;
            animation: qc-fade-up 420ms var(--qc-ease) both;
        }}
        .qc-header::after {{
            content: "";
            position: absolute; inset: 0;
            background: radial-gradient(120% 140% at 100% 0%, rgba(255,255,255,0.16), transparent 60%);
            pointer-events: none;
        }}
        .qc-header .qc-icon {{ font-size: 2.15rem; line-height: 1; filter: drop-shadow(0 2px 6px rgba(0,0,0,0.15)); }}
        .qc-header h1 {{ color: #fff; font-size: 1.5rem; font-weight: 700; margin: 0; letter-spacing: -0.01em; }}
        .qc-header p {{ color: rgba(255,255,255,0.90); margin: 0.2rem 0 0 0; font-size: 0.93rem; }}

        @media (max-width: 768px) {{
            .qc-header {{ flex-direction: column; align-items: flex-start; padding: 1.1rem 1.3rem; }}
            .qc-header h1 {{ font-size: 1.2rem; }}
            .block-container {{ padding-left: 0.7rem; padding-right: 0.7rem; }}
        }}

        /* ---------------------------------------------------------------------
           Cartes KPI
        --------------------------------------------------------------------- */
        .qc-kpi {{
            position: relative;
            background: #ffffff;
            border: 1px solid var(--qc-bordure);
            border-radius: var(--qc-radius-sm);
            padding: 0.95rem 1.15rem;
            box-shadow: var(--qc-ombre);
            height: 100%;
            transition: transform var(--qc-duree) var(--qc-ease), box-shadow var(--qc-duree) var(--qc-ease), border-color var(--qc-duree);
            animation: qc-fade-up 420ms var(--qc-ease) both;
        }}
        .qc-kpi::before {{
            content: ""; position: absolute; left: 0; top: 12%; bottom: 12%; width: 3px;
            border-radius: 3px; background: var(--kpi-color, var(--qc-primaire));
        }}
        .qc-kpi:hover {{ transform: translateY(-3px); box-shadow: var(--qc-ombre-hover); border-color: var(--kpi-color, var(--qc-primaire)); }}
        .qc-kpi-top {{ display: flex; align-items: center; justify-content: space-between; }}
        .qc-kpi-label {{ font-size: 0.76rem; font-weight: 600; color: var(--qc-neutre); text-transform: uppercase; letter-spacing: 0.04em; }}
        .qc-kpi-icon {{ font-size: 1.05rem; opacity: 0.9; }}
        .qc-kpi-value {{ font-size: 1.65rem; font-weight: 800; color: {COULEURS['texte']}; margin-top: 0.2rem; line-height: 1.1; letter-spacing: -0.01em; }}
        .qc-kpi-delta {{ font-size: 0.78rem; font-weight: 600; margin-top: 0.25rem; color: var(--kpi-color, var(--qc-primaire)); }}

        /* ---------------------------------------------------------------------
           Badges
        --------------------------------------------------------------------- */
        .qc-badge {{
            display: inline-flex; align-items: center; gap: 0.3rem;
            padding: 0.22rem 0.7rem; border-radius: 999px;
            font-size: 0.74rem; font-weight: 700; letter-spacing: 0.01em;
            transition: transform var(--qc-duree) var(--qc-ease);
        }}

        /* ---------------------------------------------------------------------
           Titres de section
        --------------------------------------------------------------------- */
        .qc-section-title {{
            display: flex; align-items: center; gap: 0.55rem;
            font-size: 1.06rem; font-weight: 700; color: {COULEURS['texte']};
            margin: 0.5rem 0 0.75rem 0;
        }}
        .qc-section-title .qc-dash {{
            width: 4px; height: 1.2rem; border-radius: 2px;
            background: linear-gradient(180deg, var(--qc-primaire), var(--qc-primaire-fonce));
            display: inline-block;
        }}

        /* ---------------------------------------------------------------------
           Cartes de fonctionnalité (accueil) — effet "verre" léger + hover lift
        --------------------------------------------------------------------- */
        .qc-feature {{
            background: rgba(255,255,255,0.9);
            backdrop-filter: blur(6px);
            border: 1px solid var(--qc-bordure);
            border-radius: var(--qc-radius-sm);
            padding: 1.15rem 1.25rem;
            height: 100%;
            transition: transform var(--qc-duree) var(--qc-ease), box-shadow var(--qc-duree) var(--qc-ease), border-color var(--qc-duree);
            animation: qc-fade-up 420ms var(--qc-ease) both;
        }}
        .qc-feature:hover {{ transform: translateY(-4px); box-shadow: var(--qc-ombre-hover); border-color: var(--qc-primaire); }}
        .qc-feature .qc-feature-num {{
            display: inline-flex; align-items: center; justify-content: center;
            width: 26px; height: 26px; border-radius: 999px;
            background: linear-gradient(135deg, var(--qc-primaire), var(--qc-primaire-fonce));
            color: white; font-weight: 700; font-size: 0.8rem; margin-right: 0.55rem;
        }}
        .qc-feature h4 {{ display: flex; align-items: center; font-size: 1rem; margin: 0 0 0.45rem 0; color: {COULEURS['texte']}; }}
        .qc-feature p {{ font-size: 0.87rem; color: var(--qc-neutre); margin: 0; line-height: 1.5; }}

        /* ---------------------------------------------------------------------
           Boutons — micro-interactions
        --------------------------------------------------------------------- */
        div.stButton > button, div.stDownloadButton > button {{
            border-radius: 9px;
            font-weight: 600;
            transition: transform 140ms var(--qc-ease), box-shadow 140ms var(--qc-ease), filter 140ms var(--qc-ease);
        }}
        div.stButton > button:hover, div.stDownloadButton > button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 4px 10px rgba(15,23,20,0.10);
            filter: brightness(1.03);
        }}
        div.stButton > button:active, div.stDownloadButton > button:active {{
            transform: translateY(0px) scale(0.99);
        }}

        /* ---------------------------------------------------------------------
           Accessibilité — focus visible clavier (WCAG 2.4.7)
        --------------------------------------------------------------------- */
        button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible,
        [tabindex]:focus-visible {{
            outline: 2px solid var(--qc-primaire) !important;
            outline-offset: 2px !important;
            border-radius: 6px;
        }}

        /* ---------------------------------------------------------------------
           Onglets
        --------------------------------------------------------------------- */
        button[data-baseweb="tab"] {{
            font-weight: 600; font-size: 0.92rem;
            transition: color var(--qc-duree) var(--qc-ease);
        }}
        div[data-baseweb="tab-highlight"] {{ background-color: var(--qc-primaire) !important; }}

        /* ---------------------------------------------------------------------
           Conteneurs "carte" (st.container(border=True))
        --------------------------------------------------------------------- */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: var(--qc-radius-sm) !important;
            transition: box-shadow var(--qc-duree) var(--qc-ease);
        }}

        /* ---------------------------------------------------------------------
           Barre latérale
        --------------------------------------------------------------------- */
        section[data-testid="stSidebar"] {{ background: #ffffff; border-right: 1px solid var(--qc-bordure); }}
        .qc-sidebar-brand {{
            display: flex; align-items: center; gap: 0.6rem;
            padding: 0.3rem 0 1rem 0; border-bottom: 1px solid var(--qc-bordure); margin-bottom: 0.9rem;
        }}
        .qc-sidebar-brand .qc-sidebar-logo {{ font-size: 1.65rem; }}
        .qc-sidebar-brand .qc-sidebar-title {{ font-weight: 800; font-size: 0.98rem; color: {COULEURS['texte']}; line-height: 1.15; }}
        .qc-sidebar-brand .qc-sidebar-sub {{ font-size: 0.72rem; color: var(--qc-neutre); }}
        [data-testid="stSidebarNav"] a {{
            border-radius: 8px !important;
            transition: background-color var(--qc-duree) var(--qc-ease), padding-left var(--qc-duree) var(--qc-ease);
        }}
        [data-testid="stSidebarNav"] a:hover {{ background-color: {COULEURS['primaire_clair']} !important; padding-left: 0.9rem !important; }}

        /* ---------------------------------------------------------------------
           Barre de progression
        --------------------------------------------------------------------- */
        div[data-testid="stProgress"] > div > div > div {{
            background-image: linear-gradient(90deg, var(--qc-primaire), var(--qc-primaire-fonce));
            transition: width 320ms var(--qc-ease);
        }}

        /* ---------------------------------------------------------------------
           Skeleton loader (chargement)
        --------------------------------------------------------------------- */
        .qc-skeleton {{
            background: linear-gradient(90deg, #ECEFEC 25%, #F5F7F5 37%, #ECEFEC 63%);
            background-size: 400% 100%;
            animation: qc-shimmer 1.4s ease-in-out infinite;
            border-radius: 8px;
            margin-bottom: 0.5rem;
        }}

        /* ---------------------------------------------------------------------
           Barre de recherche (composant champ_recherche)
        --------------------------------------------------------------------- */
        .qc-search-wrap input {{
            border-radius: 9px !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# 3. CONFIGURATION DE PAGE
# =============================================================================
def configurer_page(titre_onglet: str, icone: str):
    """À appeler en tout premier sur chaque page."""
    st.set_page_config(page_title=f"{titre_onglet} · QC Cacao", page_icon=icone, layout="wide")
    injecter_css()
    _marque_barre_laterale()


def _marque_barre_laterale():
    statut = st.session_state.get("pipeline_results") is not None
    puce = "🟢 Données chargées" if statut else "⚪ Aucune donnée"
    st.sidebar.markdown(
        f"""
        <div class="qc-sidebar-brand">
            <div class="qc-sidebar-logo">🌍</div>
            <div>
                <div class="qc-sidebar-title">QC Géospatial Cacao</div>
                <div class="qc-sidebar-sub">{puce}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# 4. COMPOSANTS VISUELS
# =============================================================================
def entete(icone: str, titre: str, sous_titre: str = None):
    """Bannière d'en-tête de page (dégradé + effet verre), cohérente sur toutes les pages."""
    sous = f"<p>{sous_titre}</p>" if sous_titre else ""
    st.markdown(
        f"""
        <div class="qc-header">
            <div class="qc-icon">{icone}</div>
            <div><h1>{titre}</h1>{sous}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def titre_section(icone: str, texte: str):
    st.markdown(
        f'<div class="qc-section-title"><span class="qc-dash"></span>{icone} {texte}</div>',
        unsafe_allow_html=True,
    )


def carte_kpi(label: str, valeur, icone: str = "📌", couleur: str = None, delta: str = None,
              delai_animation_ms: int = 0):
    """Rend une carte KPI stylée (remplace st.metric pour un rendu plus soigné)."""
    couleur = couleur or COULEURS["primaire"]
    delta_html = f'<div class="qc-kpi-delta">{delta}</div>' if delta else ""
    st.markdown(
        f"""
        <div class="qc-kpi" style="--kpi-color: {couleur}; animation-delay: {delai_animation_ms}ms;">
            <div class="qc-kpi-top">
                <span class="qc-kpi-label">{label}</span>
                <span class="qc-kpi-icon">{icone}</span>
            </div>
            <div class="qc-kpi-value">{valeur}</div>
            {delta_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def ligne_kpi(items: list):
    """
    Affiche une rangée de cartes KPI, avec un léger effet d'apparition en cascade.
    items: liste de dicts {label, valeur, icone, couleur, delta}
    """
    cols = st.columns(len(items))
    for i, (col, item) in enumerate(zip(cols, items)):
        with col:
            carte_kpi(
                item.get("label", ""), item.get("valeur", ""),
                icone=item.get("icone", "📌"), couleur=item.get("couleur"),
                delta=item.get("delta"), delai_animation_ms=i * 60,
            )


def badge(texte: str, kind: str = "neutre") -> str:
    """Retourne le HTML d'un badge coloré (à insérer via st.markdown(..., unsafe_allow_html=True))."""
    palette = {
        "succes":    ("#E6F4EA", COULEURS["succes"]),
        "attention": ("#FEF3E2", COULEURS["attention"]),
        "danger":    ("#FBEAE9", COULEURS["danger"]),
        "info":      ("#E8F0FB", COULEURS["info"]),
        "neutre":    ("#EEF1EF", COULEURS["neutre"]),
    }
    bg, fg = palette.get(kind, palette["neutre"])
    return f'<span class="qc-badge" style="background:{bg}; color:{fg};">{texte}</span>'


def squelette(nb_lignes: int = 3, hauteurs=(38, 22, 22)):
    """
    Affiche un skeleton loader (placeholders animés) — à utiliser pendant un chargement
    long (ex: exécution du pipeline) pour donner un retour visuel immédiat plutôt qu'un
    écran figé. Retourne le st.empty() correspondant pour pouvoir l'effacer ensuite.
    """
    conteneur = st.empty()
    html = "".join(
        f'<div class="qc-skeleton" style="height:{h}px; width:{100 - (i * 7) % 30}%;"></div>'
        for i, h in enumerate([hauteurs[i % len(hauteurs)] for i in range(nb_lignes)])
    )
    conteneur.markdown(html, unsafe_allow_html=True)
    return conteneur


# =============================================================================
# 5. TABLEAUX : RECHERCHE + PAGINATION
#    (le tri par colonne est déjà natif dans st.dataframe / st.data_editor)
# =============================================================================
def champ_recherche(df: pd.DataFrame, colonnes: list, cle: str, placeholder: str = "Rechercher...") -> pd.DataFrame:
    """
    Affiche un champ de recherche et retourne le DataFrame filtré (recherche insensible
    à la casse sur les colonnes indiquées). N'altère jamais les données sous-jacentes.
    """
    requete = st.text_input("🔎 Rechercher", value="", key=f"recherche_{cle}",
                             placeholder=placeholder, label_visibility="collapsed")
    if not requete:
        return df
    requete_l = requete.strip().lower()
    colonnes_valides = [c for c in colonnes if c in df.columns]
    if not colonnes_valides:
        return df
    masque = pd.Series(False, index=df.index)
    for c in colonnes_valides:
        masque = masque | df[c].astype(str).str.lower().str.contains(requete_l, na=False, regex=False)
    return df[masque]


def paginer(df: pd.DataFrame, cle: str, taille_page: int = 25) -> pd.DataFrame:
    """
    Affiche des contrôles de pagination (précédent / page X sur Y / suivant) et
    retourne la tranche de DataFrame correspondant à la page courante.
    N'affiche aucun contrôle si le tableau tient sur une seule page.
    """
    n = len(df)
    nb_pages = max(1, math.ceil(n / taille_page))
    cle_page = f"page_{cle}"
    if cle_page not in st.session_state:
        st.session_state[cle_page] = 1
    st.session_state[cle_page] = min(st.session_state[cle_page], nb_pages)

    if nb_pages > 1:
        c1, c2, c3 = st.columns([1, 2, 1])
        with c1:
            if st.button("⬅️ Précédent", key=f"prev_{cle}", disabled=st.session_state[cle_page] <= 1,
                         width="stretch"):
                st.session_state[cle_page] -= 1
                st.rerun()
        with c2:
            st.markdown(
                f"<div style='text-align:center; padding-top:0.4rem; color:{COULEURS['neutre']};'>"
                f"Page {st.session_state[cle_page]} / {nb_pages} · {n} ligne(s)</div>",
                unsafe_allow_html=True,
            )
        with c3:
            if st.button("Suivant ➡️", key=f"next_{cle}", disabled=st.session_state[cle_page] >= nb_pages,
                         width="stretch"):
                st.session_state[cle_page] += 1
                st.rerun()

    debut = (st.session_state[cle_page] - 1) * taille_page
    return df.iloc[debut:debut + taille_page]
