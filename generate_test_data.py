import random

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Polygon, box

random.seed(42)
np.random.seed(42)

N = 40

prod_rows = []
for i in range(N):
    code = f"P{i:04d}"
    prod_rows.append({
        "Code Producteur": code,
        "Genre": random.choice(["M", "F", "Homme", "femme", None]),
        "Annee Naissance": random.choice([1990, 1975, 2015, 1960, 1930, 2010]),
        "Superficie Totale": round(random.uniform(1, 8), 2) if i % 15 else 150000,
        "Superficie Cacao": round(random.uniform(0.5, 6), 2),
        "Estimation Totale": random.choice([1000, -500, 0, 2500]),
        "Recolte Totale 24-25": round(random.uniform(500, 3000), 0),
        "Volume Livre Coop 24-25": round(random.uniform(0, 3500), 0),
        "Cooperative": random.choice(["COOP A", "COOP B", "COOP C"]),
    })
prod_rows.append(dict(prod_rows[0]))
df_prod = pd.DataFrame(prod_rows)

plant_rows = []
for i in range(N):
    code_prod = f"P{i:04d}"
    plant_rows.append({
        "Code Plantation": f"P{i:04d}-P1",
        "Code Producteur": code_prod,
        "Superficie Cacao (Ha)": round(random.uniform(0.5, 6), 2),
        "Rendement": random.choice([500, 50, 2500, 0, 900]),
        "Estimation": random.choice([1000, 2000, None]),
        "Latitude": round(random.uniform(5.0, 8.0), 6),
        "Longitude": round(random.uniform(-7.5, -4.0), 6),
        "Cooperative": random.choice(["COOP A", "COOP B", "COOP C"]),
    })
plant_rows.append({
    "Code Plantation": "PORPH-P1", "Code Producteur": "PINCONNU",
    "Superficie Cacao (Ha)": 2.1, "Rendement": 700, "Estimation": 1400,
    "Latitude": 6.5, "Longitude": -5.5, "Cooperative": "COOP A",
})
df_plant = pd.DataFrame(plant_rows)

import os
os.makedirs("/home/claude/qc_app/output/_uploads", exist_ok=True)

with pd.ExcelWriter("/home/claude/qc_app/output/_uploads/test_excel.xlsx", engine="openpyxl") as w:
    df_prod.to_excel(w, sheet_name="(1) Registre Producteurs", index=False)
    df_plant.to_excel(w, sheet_name="(2) Registre Plantations", index=False)

geoms, ids = [], []
lon0, lat0 = -5.5, 6.5
for i in range(N):
    dx, dy = (i % 8) * 0.01, (i // 8) * 0.01
    poly = box(lon0 + dx, lat0 + dy, lon0 + dx + 0.005, lat0 + dy + 0.005)
    geoms.append(poly)
    ids.append(f"P{i:04d}-P1")
geoms.append(geoms[1])
ids.append(f"P{1:04d}-P1-DUP")
bad = Polygon([(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])
geoms.append(bad)
ids.append("PINVALID-P1")
extra = box(lon0 + 0.2, lat0 + 0.2, lon0 + 0.205, lat0 + 0.205)
geoms.append(extra)
ids.append("PSANSPROD-P1")

gdf = gpd.GeoDataFrame({"farms_id": ids, "geometry": geoms}, crs="EPSG:4326")
gdf.to_file("/home/claude/qc_app/output/_uploads/test_parcelles.geojson", driver="GeoJSON")

foret_poly = box(lon0 - 0.05, lat0 - 0.05, lon0 + 0.03, lat0 + 0.03)
gdf_foret = gpd.GeoDataFrame({"nom": ["Foret Test"], "geometry": [foret_poly]}, crs="EPSG:4326")
gdf_foret.to_file("/home/claude/qc_app/output/_uploads/test_forets.geojson", driver="GeoJSON")

print("Données de test générées.")
