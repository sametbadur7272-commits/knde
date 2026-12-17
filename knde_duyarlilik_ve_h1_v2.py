# -*- coding: utf-8 -*-
"""KNDE - 69 Hucre Duyarlilik Surumleri ve H1 Testi (v1 HAND haric)."""
import os
import argparse
_p = argparse.ArgumentParser()
_p.add_argument("--cikti-klasoru", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "knde_calistir_ciktilari_v2"))
_args, _ = _p.parse_known_args()
OUT_DIR = _args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)
import warnings
warnings.filterwarnings("ignore")

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

np.random.seed(42)

BASE_DIR = r"C:\Users\Msi\Desktop\a\knde_01_veri"
REF_CSV = os.path.join(OUT_DIR, "knde_puanlama_referans_v1.csv")
ADAY69_GPKG = os.path.join(BASE_DIR, "knde_aday_yaylacik_vrb_69_v1.gpkg")
OZET_CSV = os.path.join(OUT_DIR, "knde_duyarlilik_h1_ozet_v1.csv")

ref_df = pd.read_csv(REF_CSV)
c69 = gpd.read_file(ADAY69_GPKG, layer="aday_69").copy()

# h3_id uzerinden hizala (referans dosyayi degistirmeden)
m = c69.sort_values("h3_id").reset_index(drop=True)
r_al = ref_df.sort_values("h3_id").reset_index(drop=True)
assert (m["h3_id"].values == r_al["h3_id"].values).all()

def npct(s):
    return pd.Series(s).rank(pct=True, method="average").values

# Referans alt bilesenleri yeniden uretip birebir esitligini dogrula
h_sel100 = 0.5 * npct(m["hand100_v2_5m_oran"]) + 0.5 * npct(m["log_akis_v3"])
e_sel_ref = 0.25 * (
    npct(m["bina_alan_orani"]) +
    npct(m["yol_uzunluk_m"]) +
    npct(m["hastane_klinik_sayisi"]) +
    npct(m["okul_sayisi"])
)
sel_ref = 0.5 * h_sel100 + 0.5 * e_sel_ref

alt_park = r_al["alt_park_puan"].values
alt_okul = r_al["alt_okul_puan"].values
# Tam hassasiyet icin npct'yi referans alt sutunlarindan degil dogrudan ayni siralamadan da kontrol edelim:
# alt_*_puan zaten rank(pct=True) degerleridir; hassasiyet kaybi olmamasi icin rank(pct=True) yeniden alinabilir:
alt_park = npct(np.minimum(m["sure_parklar_tob_dk"].values, 15.0))
alt_okul = npct(np.minimum(m["sure_okullar_tob_dk"].values, 15.0))
# alt_hk30 referans CSV'deki sira ile birebir ayni (n=69 icinde rank/69):
alt_hk30 = pd.Series(r_al["alt_hastane_klinik_30dk_puan"].values).rank(pct=True, method="average").values
alt_ecz = npct(np.minimum(m["sure_eczane_tob_dk"].values, 15.0))
alt_ulasim = 0.5 * npct(np.minimum(m["sure_otobus_duragi_tob_dk"].values, 15.0)) + 0.5 * npct(np.minimum(m["sure_rayli_ulasim_tob_dk"].values, 15.0))
erisim_ref = (alt_park + alt_okul + alt_hk30 + alt_ecz + alt_ulasim) / 5.0
birlesik_ref_check = np.round(0.5 * sel_ref + 0.5 * erisim_ref, 4)
assert np.allclose(birlesik_ref_check, r_al["birlesik_puan"].values, atol=1e-4), "Referans eslesme hatasi!"

ref_top14 = set(ref_df.sort_values(["birlesik_puan", "h3_id"], ascending=[False, True]).head(14)["h3_id"])
ref_b_aligned = r_al["birlesik_puan"].values

scenarios = []

def add_scenario(code, label, sel_arr, er_arr, w_sel=0.5, w_er=0.5):
    fname = f"knde_duyarlilik_{code}_v1.csv"
    fpath = os.path.join(OUT_DIR, fname)
    if os.path.exists(fpath):
        raise FileExistsError(f"Dosya zaten var: {fname}")
    bir = w_sel * sel_arr + w_er * er_arr
    df_s = pd.DataFrame({
        "h3_id": m["h3_id"],
        "mahalle": m["mahalle"],
        "sel_puan": np.round(sel_arr, 4),
        "erisim_puan": np.round(er_arr, 4),
        "birlesik_puan": np.round(bir, 4),
    })
    df_s["birlesik_sira"] = pd.Series(-df_s["birlesik_puan"]).rank(method="min").astype(int)
    df_sorted = df_s.sort_values(["birlesik_puan", "h3_id"], ascending=[False, True]).reset_index(drop=True)
    df_sorted.to_csv(fpath, index=False, encoding="utf-8")

    rho, _ = spearmanr(ref_b_aligned, df_s["birlesik_puan"].values)
    top14_s = set(df_sorted.head(14)["h3_id"])
    ov_n = len(ref_top14 & top14_s)
    ov_pct = ov_n / 14.0 * 100.0
    val14 = df_sorted.loc[13, "birlesik_puan"]
    tie14 = int((df_sorted["birlesik_puan"] == val14).sum())
    h1_pass = (rho >= 0.90) and (ov_pct >= 70.0)
    scenarios.append({
        "kod": code,
        "aciklama": label,
        "dosya": f"knde_01_veri/{fname}",
        "spearman_rho": round(float(rho), 4),
        "ortusme_n": ov_n,
        "ortusme_yuzde": round(ov_pct, 1),
        "sinir_esitlik": tie14,
        "h1_durum": "GECTI" if h1_pass else "KALDI",
    })

# 1. Sel / Erisim 0.4/0.6 ve 0.6/0.4
add_scenario("sel40_erisim60", "Sel/Erisim 0,40/0,60", sel_ref, erisim_ref, 0.40, 0.60)
add_scenario("sel60_erisim40", "Sel/Erisim 0,60/0,40", sel_ref, erisim_ref, 0.60, 0.40)

# 2. Maruziyet agirligi +-20% (sel_puan icinde baz [0.5, 0.5], x0.8 ve x1.2 yeniden normallestirilmis)
for mult, mtag, mlbl in [(0.8, "eksi20", "-%20"), (1.2, "arti20", "+%20")]:
    w = np.array([0.5, 0.5 * mult])
    w /= w.sum()
    sel_m = w[0] * h_sel100 + w[1] * e_sel_ref
    add_scenario(f"maruziyet_{mtag}", f"Maruziyet agirligi {mlbl} ({w[0]:.4f}/{w[1]:.4f})", sel_m, erisim_ref)

# 3. Erisim alt endekslerinde her biri +-20% (5 alt endeks, baz=0.20)
er_dims = [
    ("park", "Park", alt_park),
    ("okul", "Okul", alt_okul),
    ("hk30", "Hastane/Klinik (30dk)", alt_hk30),
    ("eczane", "Eczane", alt_ecz),
    ("ulasim", "Ulasim", alt_ulasim),
]
for idx_d, (dcode, dlbl, _) in enumerate(er_dims):
    for mult, mtag, mlbl in [(0.8, "eksi20", "-%20"), (1.2, "arti20", "+%20")]:
        w = np.ones(5) * 0.20
        w[idx_d] *= mult
        w /= w.sum()
        er_w = sum(w[j] * er_dims[j][2] for j in range(5))
        add_scenario(f"erisim_{dcode}_{mtag}", f"Erisim {dlbl} {mlbl}", sel_ref, er_w)

# 4a. Hastane/okul sayisi maruziyetten cikarilmis
e_no2 = 0.5 * npct(m["bina_alan_orani"]) + 0.5 * npct(m["yol_uzunluk_m"])
sel_no2 = 0.5 * h_sel100 + 0.5 * e_no2
add_scenario("maruziyet_hk_okul_haric", "Maruziyet hastane/okul sayisi cikarilmis", sel_no2, erisim_ref)

# 4b. HAND esik 50 ve 200
h_sel50 = 0.5 * npct(m["hand50_v2_5m_oran"]) + 0.5 * npct(m["log_akis_v3"])
sel_50 = 0.5 * h_sel50 + 0.5 * e_sel_ref
add_scenario("hand_esik50", "HAND v2 esik 50", sel_50, erisim_ref)

h_sel200 = 0.5 * npct(m["hand200_v2_5m_oran"]) + 0.5 * npct(m["log_akis_v3"])
sel_200 = 0.5 * h_sel200 + 0.5 * e_sel_ref
add_scenario("hand_esik200", "HAND v2 esik 200", sel_200, erisim_ref)

ozet_df = pd.DataFrame(scenarios)
if os.path.exists(OZET_CSV):
    raise FileExistsError("Ozet CSV zaten var!")
ozet_df.to_csv(OZET_CSV, index=False, encoding="utf-8")

print("=== H1 DUYARLILIK SONUCLARI (Kural: rho >= 0.90 ve en zayif 14 ortusme >= %70.0) ===")
print(f"Referans: knde_01_veri/knde_puanlama_referans_v1.csv (rho=1.0000, ortusme=14/14 [%100.0])")
for _, r in ozet_df.iterrows():
    print(f"  {r['kod']:25s} | rho={r['spearman_rho']:.4f} | ortusme={r['ortusme_n']:2d}/14 (%{r['ortusme_yuzde']:5.1f}) | sinir_esit={r['sinir_esitlik']} | {r['h1_durum']} | {r['dosya']}")

n_pass = int((ozet_df["h1_durum"] == "GECTI").sum())
n_fail = int((ozet_df["h1_durum"] == "KALDI").sum())
print(f"\nToplam duyarlilik surumu: {len(ozet_df)} | GECTI: {n_pass} | KALDI: {n_fail}")
if n_fail > 0:
    print("Kalan surumler:", ozet_df[ozet_df["h1_durum"] == "KALDI"]["kod"].tolist())

# 5. Ek gorunum: sel_puan ve erisim_puan ikisi birden ust %40'ta olan hucreler
# Ust %40 = round(0.40 * 69) = 28 hucre (ayni zamanda sira <= 28 kontrolu)
n_top40 = int(round(0.40 * len(ref_df)))  # 28
sel_cut28 = ref_df["sel_puan"].nlargest(n_top40).min()
er_cut28 = ref_df["erisim_puan"].nlargest(n_top40).min()
sel_tie28 = int((ref_df["sel_puan"] == sel_cut28).sum())
er_tie28 = int((ref_df["erisim_puan"] == er_cut28).sum())

top40_sel_ids = set(ref_df.sort_values(["sel_puan", "h3_id"], ascending=[False, True]).head(n_top40)["h3_id"])
top40_er_ids = set(ref_df.sort_values(["erisim_puan", "h3_id"], ascending=[False, True]).head(n_top40)["h3_id"])
both_ids = top40_sel_ids & top40_er_ids
both_df = ref_df[ref_df["h3_id"].isin(both_ids)].sort_values(["birlesik_puan", "h3_id"], ascending=[False, True])

print(f"\n=== EK GORUNUM: SEL VE ERISIM IKISI BIRDEN UST %40 (ilk {n_top40} hucre) ===")
print(f"28. hucre sinir degeri -> sel_puan={sel_cut28:.4f} (esit={sel_tie28}), erisim_puan={er_cut28:.4f} (esit={er_tie28})")
print(f"Kesisen hucre sayisi: {len(both_df)} / 69")
print(f"Mahalle dagilimi: {both_df['mahalle'].value_counts().to_dict()}")
for _, r in both_df.iterrows():
    print(f"  {r['h3_id']} | {r['mahalle']:15s} | sel={r['sel_puan']:.4f} (sira={r['sel_sira']:2d}) | erisim={r['erisim_puan']:.4f} (sira={r['erisim_sira']:2d}) | birlesik={r['birlesik_puan']:.4f} (sira={r['birlesik_sira']:2d})")
