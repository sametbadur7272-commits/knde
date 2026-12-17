# -*- coding: utf-8 -*-
"""KNDE - Epsilon Egimli Priority-Flood (eps=1e-5), Yeni Akis & HAND v2, Kiyas ve Katki Alani."""
import datetime
import heapq
import pathlib
import sys
import geopandas as gpd
import numpy as np
import rasterio
from scipy.stats import spearmanr
from shapely.geometry import Point

np.random.seed(42)

KNDE_DIR = pathlib.Path(r"C:\Users\Msi\Desktop\a\knde_01_veri")
OLD_VERI = pathlib.Path(r"C:\Users\Msi\Desktop\a\01_veri")
GPKG_OSM = KNDE_DIR / "knde_osm_v4.gpkg"

EPS = 1e-5
print(f"Yontem: Epsilon Egimli Priority-Flood (eps={EPS}) | Python={sys.version.split()[0]} | rasterio={rasterio.__version__} | NumPy={np.__version__} | Seed=42")

with rasterio.open(str(KNDE_DIR / "knde_dem_30m_5253.tif")) as _ds:
    _tr, _crs = _ds.transform, _ds.crs
    gt = _tr.to_gdal()
    dem = _ds.read(1).astype(np.float64)
    rows, cols = dem.shape

# Epsilon egimli Priority-Flood
filled = dem.copy()
visited = np.zeros((rows, cols), dtype=bool)
pq = []
for r in range(rows):
    for c in range(cols):
        if r in (0, rows-1) or c in (0, cols-1):
            visited[r, c] = True
            heapq.heappush(pq, (filled[r, c], r, c))

dr, dc = [-1,-1,0,1,1,1,0,-1], [0,1,1,1,0,-1,-1,-1]
dist = [1.0,1.4142,1.0,1.4142,1.0,1.4142,1.0,1.4142]
while pq:
    z, r, c = heapq.heappop(pq)
    for k in range(8):
        nr, nc = r+dr[k], c+dc[k]
        if 0 <= nr < rows and 0 <= nc < cols and not visited[nr, nc]:
            visited[nr, nc] = True
            if filled[nr, nc] <= z:
                filled[nr, nc] = z + EPS
            heapq.heappush(pq, (filled[nr, nc], nr, nc))

fdir = np.full((rows, cols), -1, dtype=np.int8)
for r in range(1, rows-1):
    for c in range(1, cols-1):
        bs, bk = 0.0, -1
        for k in range(8):
            s = (filled[r, c] - filled[r+dr[k], c+dc[k]]) / (30.0 * dist[k])
            if s > bs:
                bs, bk = s, k
        fdir[r, c] = bk

order = np.argsort(-filled.ravel())
acc = np.ones((rows, cols), dtype=np.float64)
for idx in order:
    r, c = divmod(int(idx), cols)
    k = fdir[r, c]
    if k >= 0:
        acc[r+dr[k], c+dc[k]] += acc[r, c]

def save_tif(name, arr):
    with rasterio.open(str(KNDE_DIR / name), "w", driver="GTiff", height=rows, width=cols, count=1, dtype="float32", crs=_crs, transform=_tr) as _ods:
        _ods.write(arr.astype(np.float32), 1)

save_tif("knde_akis_birikimi_v3.tif", acc)

bb_poly = gpd.read_file(GPKG_OSM, layer="indirme_bbox").geometry.iloc[0]
bb_b = bb_poly.bounds
in_bb = np.zeros((rows, cols), dtype=bool)
for r in range(rows):
    y = gt[3] + (r + 0.5) * gt[5]
    for c in range(cols):
        x = gt[0] + (c + 0.5) * gt[1]
        if bb_poly.contains(Point(x, y)):
            in_bb[r, c] = True
n_bb = int(in_bb.sum())

print(f"BBox ici fdir=-1 sayisi: {int(((fdir == -1) & in_bb).sum())} / {n_bb}")

drain_geom = gpd.read_file(GPKG_OSM, layer="su_hatlari").geometry.iloc[0]

print("\n=== YENI HAND v2 & ESKI v1 KIYAS (BBox ici n_bb=" + str(n_bb) + ") ===")
for th in [50, 100, 200]:
    is_stream = acc >= th
    tot_m = sum(30.0 * dist[fdir[r, c]] for r in range(1, rows-1) for c in range(1, cols-1) if is_stream[r, c] and fdir[r, c] >= 0)
    stream_pts = gpd.GeoSeries([Point(gt[0]+(c+0.5)*gt[1], gt[3]+(r+0.5)*gt[5]) for r, c in zip(*np.where(is_stream))], crs="EPSG:5253").union_all()
    drain_d = float(drain_geom.distance(stream_pts))

    hand = np.full((rows, cols), -9999.0, dtype=np.float64)
    for r in range(rows):
        for c in range(cols):
            cr, cc = r, c
            steps = 0
            while not is_stream[cr, cc] and fdir[cr, cc] >= 0 and steps < 1000:
                k = fdir[cr, cc]
                cr, cc = cr + dr[k], cc + dc[k]
                steps += 1
            if is_stream[cr, cc]:
                hand[r, c] = max(0.0, dem[r, c] - dem[cr, cc])
    save_tif(f"knde_hand_{th}_v2.tif", hand)

    hb = hand[in_bb]
    nan_cnt = int((hb < 0).sum())
    hb_v = hb[hb >= 0]
    p2 = (hb_v <= 2.0).sum() / n_bb * 100.0
    p5 = (hb_v <= 5.0).sum() / n_bb * 100.0
    p10 = (hb_v <= 10.0).sum() / n_bb * 100.0

    # Eski v1 ile kiyas (her ikisinin gecerli oldugu BBox pikselleri)
    with rasterio.open(str(KNDE_DIR / f"knde_hand_{th}_v1.tif")) as _oo:
        old_h = _oo.read(1)[in_bb]
    ods_old = None
    both = (hb >= 0) & (old_h >= 0)
    rho, _ = spearmanr(hb[both], old_h[both])
    mae = float(np.abs(hb[both] - old_h[both]).mean())
    print(f"  Esik {th:3d}: dere={tot_m/1000:.2f} km | drain_mesafe={drain_d:.1f} m | NaN={nan_cnt} | <=2m=%{p2:.1f} <=5m=%{p5:.1f} <=10m=%{p10:.1f} || v1 vs v2 (n={int(both.sum())}): rho={rho:+.4f}, MAE={mae:.2f} m")

# Yaylacik yukari katki alani
mah = gpd.read_file(OLD_VERI / "buca_aday_mahalleler_5253.gpkg", layer="mahalleler")
yay = mah[mah["mahalle"] == "Yaylacık"].geometry.iloc[0]
up_mask = np.zeros((rows, cols), dtype=bool)
stack = []
for r in range(rows):
    y = gt[3] + (r + 0.5) * gt[5]
    for c in range(cols):
        x = gt[0] + (c + 0.5) * gt[1]
        if yay.contains(Point(x, y)):
            up_mask[r, c] = True; stack.append((r, c))
while stack:
    cr, cc = stack.pop()
    for k in range(8):
        nr, nc = cr+dr[k], cc+dc[k]
        if 0 <= nr < rows and 0 <= nc < cols and not up_mask[nr, nc]:
            fk = fdir[nr, nc]
            if fk >= 0 and (nr+dr[fk] == cr) and (nc+dc[fk] == cc):
                up_mask[nr, nc] = True; stack.append((nr, nc))

out_pts = [(gt[0]+(c+0.5)*gt[1], gt[3]+(r+0.5)*gt[5]) for r, c in zip(*np.where(up_mask)) if not bb_poly.contains(Point(gt[0]+(c+0.5)*gt[1], gt[3]+(r+0.5)*gt[5]))]
print(f"\nYaylacik yukari katki alani (v2): {up_mask.sum()*0.09:.2f} ha | BBox disina tasan hucre: {len(out_pts)} ({len(out_pts)*0.09:.2f} ha)")
if out_pts:
    xs_o, ys_o = [p[0] for p in out_pts], [p[1] for p in out_pts]
    print(f"  Tasma yonu (m): bati={max(0,bb_b[0]-min(xs_o)):.1f}, dogu={max(0,max(xs_o)-bb_b[2]):.1f}, guney={max(0,bb_b[1]-min(ys_o)):.1f}, kuzey={max(0,max(ys_o)-bb_b[3]):.1f}")

with open(KNDE_DIR / "knde_karar_kaydi_v1.txt", "a", encoding="utf-8") as f:
    f.write(f"UTC: {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} | Epsilon Egimli Priority-Flood (eps={EPS}, rasterio={rasterio.__version__}, NumPy={np.__version__}). Sinirlilik: epsilon yontemi duz alanda yapay akis yonu atar, kanalizasyon ve kapatilmis dere temsil edilmez.\n")
