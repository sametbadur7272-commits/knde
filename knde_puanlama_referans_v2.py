# -*- coding: utf-8 -*-
"""KNDE - 69 Hucre Sabit Aday Alan Referans Puanlama (v2, esik 100, esit agirlikli)."""
import json
import os
import argparse
_p = argparse.ArgumentParser()
_p.add_argument("--cikti-klasoru", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "knde_calistir_ciktilari_v2"))
_args, _ = _p.parse_known_args()
OUT_DIR = _args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)
import subprocess
import warnings
warnings.filterwarnings("ignore")

import geopandas as gpd
import numpy as np
import pandas as pd
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

np.random.seed(42)

BASE_DIR = r"C:\Users\Msi\Desktop\a\knde_01_veri"
ADAY69_GPKG = os.path.join(BASE_DIR, "knde_aday_yaylacik_vrb_69_v1.gpkg")
OSM_GPKG = os.path.join(BASE_DIR, "knde_osm_v5_erisim.gpkg")
YAYA_GPKG = os.path.join(BASE_DIR, "knde_yaya_agi_v1.gpkg")
OUT_CSV = os.path.join(OUT_DIR, "knde_puanlama_referans_v1.csv")

if os.path.exists(OUT_CSV):
    raise FileExistsError("Cikti dosyasi zaten mevcut, uzerine yazilmiyor.")

c69 = gpd.read_file(ADAY69_GPKG, layer="aday_69").copy()
c69 = c69.sort_values("h3_id").reset_index(drop=True)

# 1. Tobler agi uzerinden construction cikarilmis hastane_klinik (13 kayit) kontrolu
ginfo = json.loads(subprocess.check_output([r"C:\Program Files\QGIS 3.44.14\bin\gdalinfo.exe", "-json", os.path.join(BASE_DIR, "knde_dem_30m_5253.tif")]))
ul, lr = ginfo["cornerCoordinates"]["upperLeft"], ginfo["cornerCoordinates"]["lowerRight"]
r_cnt, c_cnt = ginfo["size"][1], ginfo["size"][0]
px_w, px_h = (lr[0] - ul[0]) / c_cnt, (lr[1] - ul[1]) / r_cnt
dem = np.array(Image.open(os.path.join(BASE_DIR, "knde_dem_30m_5253.tif")), dtype=np.float64)

def get_z(x, y):
    cc = min(max(int((x - ul[0]) / px_w), 0), c_cnt - 1)
    rr = min(max(int((y - ul[1]) / px_h), 0), r_cnt - 1)
    return float(dem[rr, cc])

edges = gpd.read_file(YAYA_GPKG, layer="kenarlar")
node_map, node_coords = {}, []
def get_nid(pt):
    k = (round(pt[0], 1), round(pt[1], 1))
    if k not in node_map:
        node_map[k] = len(node_coords)
        node_coords.append(k)
    return node_map[k]

rows_t, cols_t, w_tob = [], [], []
for _, ed in edges.iterrows():
    cs = list(ed.geometry.coords)
    u, v = get_nid(cs[0]), get_nid(cs[-1])
    L = max(float(ed["uzunluk_m"]), 0.1)
    if ed["egim_yok"] == 1:
        s_uv, s_vu = 0.0, 0.0
    else:
        dz = get_z(cs[-1][0], cs[-1][1]) - get_z(cs[0][0], cs[0][1])
        s_uv, s_vu = dz / L, -dz / L
    v_uv = 6.0 * np.exp(-3.5 * abs(s_uv + 0.05))
    v_vu = 6.0 * np.exp(-3.5 * abs(s_vu + 0.05))
    rows_t.extend([u, v]); cols_t.extend([v, u])
    w_tob.extend([(L / 1000.0) / v_uv * 60.0, (L / 1000.0) / v_vu * 60.0])

N = len(node_coords)
G_tob = csr_matrix((w_tob, (rows_t, cols_t)), shape=(N, N))
node_tree = cKDTree(np.array(node_coords))

c69_pts = np.column_stack([c69["merkez_x"], c69["merkez_y"]])
c69_dist, c69_nid = node_tree.query(c69_pts)
c69_snap_min = (c69_dist / 1000.0) / 5.0 * 60.0

hk = gpd.read_file(OSM_GPKG, layer="hastane_klinik")
ot_hk = hk["other_tags"].fillna("").astype(str)
const_hk = ot_hk.str.extract(r'"construction"=>"([^"]+)"', expand=False).fillna("")
bldg_hk = ot_hk.str.extract(r'"building"=>"([^"]+)"', expand=False).fillna("")
hk_clean = hk[(const_hk == "") & (bldg_hk != "construction")].copy()

hk_pts = np.column_stack([hk_clean.geometry.centroid.x, hk_clean.geometry.centroid.y])
hk_dist, hk_nid = node_tree.query(hk_pts)
hk_snap_min = (hk_dist / 1000.0) / 5.0 * 60.0
dist_hk = dijkstra(G_tob, directed=True, indices=hk_nid)
tot_hk = dist_hk[:, c69_nid] + hk_snap_min[:, None] + c69_snap_min[None, :]
sure_hk_clean = np.round(np.min(tot_hk, axis=0), 2)

fark_hk = np.abs(sure_hk_clean - c69["sure_hastane_klinik_tob_dk"].values).max()
print(f"Normallestirme: Yuzdelik sira (rank(pct=True, method='average')), n=69 hucre icinde.")
print(f"Yon: Yuksek puan = yuksek sel riski / uzun erisim suresi / zayif birlesik durum (sira 1 = en zayif hucre).")
print(f"hastane_klinik (construction cikarilmis n={len(hk_clean)}) vs mevcut (n={len(hk)}) 69 hucre maks sure farki: {fark_hk:.2f} dk")

def npct(s):
    return pd.Series(s).rank(pct=True, method="average").values

# 2. Sel puani (v2, esik 100, esit agirlikli: 0.5 tehlike + 0.5 maruziyet)
h_sel = 0.5 * npct(c69["hand100_v2_5m_oran"]) + 0.5 * npct(c69["log_akis_v3"])
e_sel = 0.25 * (
    npct(c69["bina_alan_orani"]) +
    npct(c69["yol_uzunluk_m"]) +
    npct(c69["hastane_klinik_sayisi"]) +
    npct(c69["okul_sayisi"])
)
e_zero = (
    (c69["bina_alan_orani"] == 0) &
    (c69["yol_uzunluk_m"] == 0) &
    (c69["hastane_klinik_sayisi"] == 0) &
    (c69["okul_sayisi"] == 0)
)
e_sel[e_zero] = 0.0
sel_puan = 0.5 * h_sel + 0.5 * e_sel
sel_puan[e_sel == 0] = 0.0

# 3. Erisim puani (5 ayri alt endeks esit agirlikli: park 15dk, okul 15dk, hastane_klinik 30dk, eczane 15dk, ulasim [0.5 otobus 15dk + 0.5 rayli 15dk])
alt_park = npct(np.minimum(c69["sure_parklar_tob_dk"].values, 15.0))
alt_okul = npct(np.minimum(c69["sure_okullar_tob_dk"].values, 15.0))
alt_hk30 = npct(np.minimum(sure_hk_clean, 30.0))
alt_ecz = npct(np.minimum(c69["sure_eczane_tob_dk"].values, 15.0))
alt_ulasim = 0.5 * npct(np.minimum(c69["sure_otobus_duragi_tob_dk"].values, 15.0)) + 0.5 * npct(np.minimum(c69["sure_rayli_ulasim_tob_dk"].values, 15.0))
erisim_puan = (alt_park + alt_okul + alt_hk30 + alt_ecz + alt_ulasim) / 5.0

# 4. Birlesik puan (esit agirlikli: 0.5 sel_puan + 0.5 erisim_puan)
birlesik_puan = 0.5 * sel_puan + 0.5 * erisim_puan

out = pd.DataFrame({
    "h3_id": c69["h3_id"],
    "mahalle": c69["mahalle"],
    "duz_alan_bayrak": c69["duz_alan_bayrak"],
    "sel_tehlike_puan": np.round(h_sel, 4),
    "sel_maruziyet_puan": np.round(e_sel, 4),
    "sel_puan": np.round(sel_puan, 4),
    "sel_sira": pd.Series(-sel_puan).rank(method="min").astype(int),
    "alt_park_puan": np.round(alt_park, 4),
    "alt_okul_puan": np.round(alt_okul, 4),
    "alt_hastane_klinik_30dk_puan": np.round(alt_hk30, 4),
    "alt_eczane_puan": np.round(alt_ecz, 4),
    "alt_ulasim_puan": np.round(alt_ulasim, 4),
    "erisim_puan": np.round(erisim_puan, 4),
    "erisim_sira": pd.Series(-erisim_puan).rank(method="min").astype(int),
    "birlesik_puan": np.round(birlesik_puan, 4),
    "birlesik_sira": pd.Series(-birlesik_puan).rank(method="min").astype(int),
})

out = out.sort_values(["birlesik_puan", "h3_id"], ascending=[False, True]).reset_index(drop=True)
out.to_csv(OUT_CSV, index=False, encoding="utf-8")

print(f"\n=== PUAN DAGILIM OZETI (n={len(out)}) ===")
for col in ["sel_puan", "erisim_puan", "birlesik_puan"]:
    v = out[col]
    print(f"  {col:14s}: min={v.min():.4f} | p25={v.quantile(0.25):.4f} | med={v.median():.4f} | p75={v.quantile(0.75):.4f} | max={v.max():.4f}")

# En zayif 14 hucre ve sinirda esitlik kontrolu
val_14 = out.loc[13, "birlesik_puan"]
esit_sinir = (out["birlesik_puan"] == val_14).sum()
print(f"\nEn zayif 14. hucre sinir puani: {val_14:.4f} (sinirda esit puanli hucre sayisi: {esit_sinir})")

print("\n=== EN ZAYIF 14 HUCRE (BIRLESIK PUANA GORE) ===")
top14 = out.head(14)
print(f"Mahalle dagilimi (en zayif 14): {top14['mahalle'].value_counts().to_dict()}")
for i, r in top14.iterrows():
    print(f"  {i+1:2d}. {r['h3_id']} | {r['mahalle']:15s} | birlesik={r['birlesik_puan']:.4f} (sira={r['birlesik_sira']:2d}) | sel={r['sel_puan']:.4f} (sira={r['sel_sira']:2d}) | erisim={r['erisim_puan']:.4f} (sira={r['erisim_sira']:2d}) | duz={r['duz_alan_bayrak']}")
