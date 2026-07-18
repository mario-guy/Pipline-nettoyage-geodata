# Application QC Géospatial Cacao (Streamlit)

Interface interactive pour le pipeline de contrôle qualité (`main.py` d'origine),
avec revue manuelle des anomalies, carte interactive, tableau de bord et export.

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

```bash
streamlit run app.py
```

L'application s'ouvre dans le navigateur (par défaut http://localhost:8501).

## Structure

```
app.py                     # Page d'accueil
pages/
  1_📂_Import_et_Pipeline.py  # Upload des fichiers + exécution du pipeline (mise en cache)
  2_⚠️_Anomalies.py           # Revue par lot de toutes les anomalies (persistées)
  3_🗺️_Carte.py               # Carte interactive Folium (seuil de proximité ajustable)
  4_📊_Indicateurs.py          # Tableau de bord (KPIs + graphiques Plotly)
  5_💾_Export.py               # Génération et téléchargement des livrables finaux

pipeline_runner.py         # Ré-orchestration du pipeline main.py -> dict de résultats
persistence.py             # Persistance SQLite des décisions manuelles (output/decisions.db)
decisions_apply.py         # Applique les décisions manuelles (GARDER/SUPPRIMER) sur gdf_clean/gdf_removed
anomalies_ui.py            # Composant réutilisable de revue par lot (sélection + action groupée)

config.py, loader.py, geo_processing.py, excel_processing.py,
jointures.py, cartographie.py, reporting.py, utils.py   # Modules originaux du pipeline (inchangés,
                                                          # sauf un correctif mineur dans excel_processing.py)
```

## Utilisation

1. **📂 Import & Pipeline** : chargez le classeur Excel (feuilles *(1) Registre Producteurs*
   et *(2) Registre Plantations*) et le GeoJSON des parcelles (+ GeoJSON forêts en option),
   ajustez les seuils, puis cliquez sur **Lancer le pipeline**. Les résultats restent en
   mémoire (session) tant que vous ne relancez pas le pipeline.
2. **⚠️ Anomalies** : pour chaque catégorie, cochez les lignes concernées puis appliquez
   une action groupée (Conserver / Supprimer / Marquer vérifié / Annuler). Ces décisions
   sont sauvegardées dans `output/decisions.db` (SQLite) et **persistent d'une session à
   l'autre**.
3. **🗺️ Carte** : la carte reflète automatiquement les décisions manuelles prises sur les
   anomalies géospatiales (une parcelle marquée « Conserver » est réintégrée, une parcelle
   marquée « Supprimer » est retirée).
4. **📊 Indicateurs** : KPIs et graphiques recalculés en tenant compte des décisions.
5. **💾 Export** : régénère tous les fichiers finaux (rapport Excel, GeoJSON nettoyé,
   export Power BI, carte HTML...) en intégrant l'état courant, avec boutons de
   téléchargement.

## Design système (v2)

`style.py` centralise l'identité visuelle : palette, typographie (Inter), animations
CSS légères (`transform`/`opacity` uniquement, conformes aux bonnes pratiques de
performance), glassmorphism léger sur l'en-tête, cartes KPI avec effet de survol,
badges de statut, focus visible au clavier (WCAG 2.4.7), et respecte
`prefers-reduced-motion`.

Les tableaux volumineux (`anomalies_ui.py`, bilan des décisions) disposent d'une
**recherche** (`champ_recherche`) et d'une **pagination** (`paginer`) réimplémentées en
Python — le tri par colonne reste nativement disponible en cliquant sur l'en-tête de
`st.data_editor` / `st.dataframe`.

### Limites inhérentes à Streamlit (transparence)
Streamlit régénère le script complet à chaque interaction et le composant tableau
s'exécute dans un rendu interne non stylable en profondeur (pas de scrollbar
personnalisée, pas de tri custom). Les animations sont donc volontairement discrètes
(220-420ms) pour rester agréables sans devenir répétitives à chaque re-render, plutôt
que de viser des transitions de page façon application React (Linear, Stripe...).


## Note technique

Un correctif mineur a été apporté à `excel_processing.py` (`traiter_rendements`) : la
colonne « Rendement » pouvait être de type `int64` et provoquer une erreur pandas
(`LossySetitemError`) lors de l'écriture d'une valeur recalculée en `float`. Un cast
défensif a été ajouté (`.astype(float)`), sans changement de comportement fonctionnel.
