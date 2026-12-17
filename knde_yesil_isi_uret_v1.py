# -*- coding: utf-8 -*-
"""KNDE - Yeşil Örtü ve Isı Ham Göstergeleri Üretim Betiği (v1)."""
import argparse
import os
import requests
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.windows import from_bounds
from rasterio.mask import mask
from rasterio.enums import Resampling
import osmium
import shapely.wkb as wkblib
from shapely.geometry import box

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser(description="KNDE yeşil örtü ve ısı ham göstergeleri (v1)")
parser.add_argument("--cikti-klasoru", default=os.path.join(BASE_DIR, "knde_ham_ciktilari_v2"), help="Çıktı klasörü")
args = parser.parse_args()
OUT_DIR = args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)

aday69 = gpd.read_file(os.path.join(BASE_DIR, "knde_aday_yaylacik_vrb_69_v1.gpkg"), layer="aday_69")
if aday69.crs is None or aday69.crs.to_epsg() != 5253:
    aday69 = aday69.to_crs(5253)
bbox_4326 = list(aday69.to_crs(4326).total_bounds)
u69 = aday69.geometry.union_all()

# 1. Sentinel-2 L2A (Planetary Computer, DN - 1000, SCL mask)
tok_s2 = requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-2-l2a", timeout=20).json()["token"]
ndvi_res = {}
for season, dt in [("yaz", "2025-08-31T00:00:00Z/2025-08-31T23:59:59Z"),
                   ("kis", "2025-02-10T00:00:00Z/2025-02-10T23:59:59Z")]:
    pc_f = requests.post("https://planetarycomputer.microsoft.com/api/stac/v1/search", json={
        "collections": ["sentinel-2-l2a"], "bbox": bbox_4326, "datetime": dt, "limit": 1
    }, timeout=30).json()["features"][0]
    with rasterio.open(pc_f["assets"]["B04"]["href"] + "?" + tok_s2) as sr, \
         rasterio.open(pc_f["assets"]["B08"]["href"] + "?" + tok_s2) as sn, \
         rasterio.open(pc_f["assets"]["SCL"]["href"] + "?" + tok_s2) as ss:
        b = aday69.to_crs(sr.crs).total_bounds
        win = from_bounds(b[0]-50, b[1]-50, b[2]+50, b[3]+50, sr.transform)
        r_dn = sr.read(1, window=win).astype("float32") - 1000.0
        n_dn = sn.read(1, window=win).astype("float32") - 1000.0
        tr = sr.window_transform(win)
        win_s = from_bounds(b[0]-50, b[1]-50, b[2]+50, b[3]+50, ss.transform)
        scl = ss.read(1, window=win_s, out_shape=r_dn.shape, resampling=Resampling.nearest)
        ndvi = np.where((~np.isin(scl, [0, 1, 3, 8, 9, 10])) & ((n_dn + r_dn) > 0), (n_dn - r_dn) / (n_dn + r_dn), np.nan)
        tmp_tif = os.path.join(OUT_DIR, f"s2_ndvi_{season}_v1.tif")
        with rasterio.open(tmp_tif, "w", driver="GTiff", height=ndvi.shape[0], width=ndvi.shape[1],
                           count=1, dtype="float32", crs=sr.crs, transform=tr, nodata=np.nan) as dst:
            dst.write(ndvi, 1)
    with rasterio.open(tmp_tif) as src:
        aday_s = aday69.to_crs(src.crs)
        meds = []
        for geom in aday_s.geometry:
            a, _ = mask(src, [geom], crop=True, nodata=np.nan)
            vals = a[0][~np.isnan(a[0])]
            meds.append(float(np.median(vals)) if len(vals) else np.nan)
        ndvi_res[season] = meds

# 2. Landsat C2 L2 LST (Planetary Computer)
pc_l = requests.post("https://planetarycomputer.microsoft.com/api/stac/v1/search", json={
    "collections": ["landsat-c2-l2"], "bbox": bbox_4326,
    "datetime": "2025-08-31T00:00:00Z/2025-08-31T23:59:59Z", "limit": 1
}, timeout=30).json()["features"][0]
tok_l = requests.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/landsat-c2-l2", timeout=20).json()["token"]
with rasterio.open(pc_l["assets"]["lwir11"]["href"] + "?" + tok_l) as sl:
    aday_l = aday69.to_crs(sl.crs)
    lst_means = []
    for geom in aday_l.geometry:
        a, _ = mask(sl, [geom], crop=True, nodata=0)
        vals = a[0][a[0] > 0].astype("float32") * np.float32(0.00341802) + np.float32(149.0)
        lst_means.append(float(np.mean(vals)) if len(vals) else np.nan)

# 3. OSM park_oran & genis_yesil_oran
park = gpd.read_file(os.path.join(BASE_DIR, "knde_osm_v5_erisim.gpkg"), layer="parklar")
if park.crs is None or park.crs.to_epsg() != 5253:
    park = park.to_crs(5253)
park_u = park[park.intersects(u69)].geometry.intersection(u69).union_all()
park_oran = aday69.geometry.apply(lambda c: c.intersection(park_u).area / c.area).values

minx, miny, maxx, maxy = aday69.to_crs(4326).total_bounds
bbox_poly = box(minx, miny, maxx, maxy)
targets = {"leisure": {"park", "garden"}, "landuse": {"forest", "grass"}, "natural": {"wood", "grassland"}}
wkbfab = osmium.geom.WKBFactory()
geoms = []
class Handler(osmium.SimpleHandler):
    def area(self, a):
        for k, vals in targets.items():
            if a.tags.get(k) in vals:
                try:
                    g = wkblib.loads(wkbfab.create_multipolygon(a), hex=True)
                    if g.intersects(bbox_poly):
                        geoms.append(g)
                except Exception:
                    pass
                return
Handler().apply_file(os.path.join(BASE_DIR, "turkey-latest.osm.pbf"), locations=True)
green_gdf = gpd.GeoDataFrame(geometry=geoms, crs=4326).to_crs(5253)
green_u = green_gdf[green_gdf.intersects(u69)].geometry.intersection(u69).union_all()
genis_yesil_oran = aday69.geometry.apply(lambda c: c.intersection(green_u).area / c.area).values

out_df = pd.DataFrame({
    "h3_id": aday69["h3_id"].values,
    "ndvi_yaz_medyan": ndvi_res["yaz"],
    "ndvi_kis_medyan": ndvi_res["kis"],
    "park_oran": park_oran,
    "genis_yesil_oran": genis_yesil_oran,
    "lst_yaz_ort_K": lst_means,
})
out_df.to_csv(os.path.join(OUT_DIR, "knde_yesil_isi_ham_gostergeler_v2.csv"), index=False)

with open(os.path.join(OUT_DIR, "README_gostergeler.txt"), "w", encoding="utf-8") as f:
    f.write(
        "h3_id: H3 Res 10 hücre kimliği (birim: metin, kaynak: knde_aday_yaylacik_vrb_69_v1.gpkg, yön: nötr)\n"
        "ndvi_yaz_medyan: Yaz NDVI hücre medyanı (birim: boyutsuz [-1, 1], kaynak: Sentinel-2 L2A 2025-08-31 Planetary Computer, yön: yüksek = daha fazla yeşil örtü)\n"
        "ndvi_kis_medyan: Kış NDVI hücre medyanı (birim: boyutsuz [-1, 1], kaynak: Sentinel-2 L2A 2025-02-10 Planetary Computer, yön: yüksek = daha fazla kalıcı yeşil örtü)\n"
        "park_oran: Hücre içi kırpılmış park alanı oranı (birim: oran [0, 1], kaynak: OSM knde_osm_v5_erisim.gpkg parklar, yön: yüksek = daha fazla park alanı)\n"
        "genis_yesil_oran: Hücre içi kırpılmış geniş yeşil alan oranı (birim: oran [0, 1], kaynak: OSM turkey-latest.osm.pbf park/garden/forest/grass/wood/grassland, yön: yüksek = daha fazla yeşil alan)\n"
        "lst_yaz_ort_K: Yaz yüzey sıcaklığı hücre ortalaması (birim: Kelvin, kaynak: Landsat 9 C2 L2 lwir11 2025-08-31 Planetary Computer, yön: yüksek = daha yüksek yüzey sıcaklığı)\n"
    )
print("URETIM_TAMAMLANDI:", len(out_df))
