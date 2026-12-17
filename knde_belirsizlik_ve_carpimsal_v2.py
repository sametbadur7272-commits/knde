# -*- coding: utf-8 -*-
"""KNDE - 69 Hucre Belirsizlik Bandi (17+1 surum), En Zayif 14 Kararliligi ve Carpimsal Surum."""
import os
import argparse
_p = argparse.ArgumentParser()
_p.add_argument("--cikti-klasoru", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "knde_calistir_ciktilari_v2"))
_args, _ = _p.parse_known_args()
OUT_DIR = _args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

np.random.seed(42)

BASE_DIR = r"C:\Users\Msi\Desktop\a\knde_01_veri"
REF_CSV = os.path.join(OUT_DIR, "knde_puanlama_referans_v1.csv")
OZET_CSV = os.path.join(OUT_DIR, "knde_duyarlilik_h1_ozet_v1.csv")
OUT_BAND = os.path.join(OUT_DIR, "knde_belirsizlik_bandi_v1.csv")
OUT_CARP = os.path.join(OUT_DIR, "knde_duyarlilik_carpimsal_v1.csv")

for p in [OUT_BAND, OUT_CARP]:
    if os.path.exists(p):
        raise FileExistsError(f"Dosya zaten var: {os.path.basename(p)}")

ref = pd.read_csv(REF_CSV)
ozet = pd.read_csv(OZET_CSV)

# Tum 18 surumun (referans + 17 duyarlilik) birlesik_sira degerlerini h3_id uzerinde topla
base = ref[["h3_id", "mahalle", "birlesik_puan", "birlesik_sira"]].rename(
    columns={"birlesik_sira": "sira_ref", "birlesik_puan": "puan_ref"}
)

sira_cols = ["sira_ref"]
top14_sets_17 = {}
ref_top14 = set(ref.sort_values(["birlesik_puan", "h3_id"], ascending=[False, True]).head(14)["h3_id"])

for _, row in ozet.iterrows():
    kod = row["kod"]
    fname = os.path.basename(row["dosya"])
    df_s = pd.read_csv(os.path.join(BASE_DIR, fname))
    col_name = f"sira_{kod}"
    base = base.merge(df_s[["h3_id", "birlesik_sira"]].rename(columns={"birlesik_sira": col_name}), on="h3_id", how="left")
    sira_cols.append(col_name)
    top14_sets_17[kod] = set(df_s.sort_values(["birlesik_puan", "h3_id"], ascending=[False, True]).head(14)["h3_id"])

mat = base[sira_cols].values
base["sira_min"] = mat.min(axis=1).astype(int)
base["sira_medyan"] = np.round(np.median(mat, axis=1), 1)
base["sira_maks"] = mat.max(axis=1).astype(int)
base["bant_genisligi"] = (base["sira_maks"] - base["sira_min"]).astype(int)

band_out = base[["h3_id", "mahalle", "puan_ref", "sira_ref", "sira_min", "sira_medyan", "sira_maks", "bant_genisligi"]].sort_values(
    ["sira_ref", "h3_id"]
).reset_index(drop=True)
band_out.to_csv(OUT_BAND, index=False, encoding="utf-8")

bw = band_out["bant_genisligi"]
print("=== 1. BELIRSIZLIK BANDI DAGILIMI (18 surum: ref + 17 duyarlilik, n=69) ===")
print(f"Bant genisligi (maks - min): min={int(bw.min())} | medyan={bw.median():.1f} | maks={int(bw.max())}")

dar5 = band_out.sort_values(["bant_genisligi", "sira_ref", "h3_id"], ascending=[True, True, True]).head(5)
genis5 = band_out.sort_values(["bant_genisligi", "sira_ref", "h3_id"], ascending=[False, True, True]).head(5)
print("\nEn dar bantli 5 hucre:")
for _, r in dar5.iterrows():
    print(f"  {r['h3_id']} | {r['mahalle']:15s} | ref_sira={r['sira_ref']:2d} | min={r['sira_min']:2d} | med={r['sira_medyan']:4.1f} | maks={r['sira_maks']:2d} | bant={r['bant_genisligi']:2d}")

print("\nEn genis bantli 5 hucre:")
for _, r in genis5.iterrows():
    print(f"  {r['h3_id']} | {r['mahalle']:15s} | ref_sira={r['sira_ref']:2d} | min={r['sira_min']:2d} | med={r['sira_medyan']:4.1f} | maks={r['sira_maks']:2d} | bant={r['bant_genisligi']:2d}")

print("\n=== 2. REFERANS EN ZAYIF 14 HUCRE KARARLILIGI ===")
all17_stay = [h for h in ref_top14 if all(h in top14_sets_17[k] for k in top14_sets_17)]
no_sel60_keys = [k for k in top14_sets_17 if k != "sel60_erisim40"]
ex16_stay = [h for h in ref_top14 if all(h in top14_sets_17[k] for k in no_sel60_keys)]
print(f"Tum 17 duyarlilik surumunde en zayif 14'te kalan: {len(all17_stay)} / 14")
print(f"sel60_erisim40 haric 16 surumde en zayif 14'te kalan: {len(ex16_stay)} / 14")

print("\n=== 3. CARPIMSAL SURUM (sel_puan * erisim_puan) ===")
carp_df = ref[["h3_id", "mahalle", "sel_puan", "erisim_puan"]].copy()
carp_df["birlesik_puan"] = np.round(carp_df["sel_puan"] * carp_df["erisim_puan"], 4)
carp_df["birlesik_sira"] = pd.Series(-carp_df["birlesik_puan"]).rank(method="min").astype(int)
carp_sorted = carp_df.sort_values(["birlesik_puan", "h3_id"], ascending=[False, True]).reset_index(drop=True)
carp_sorted.to_csv(OUT_CARP, index=False, encoding="utf-8")

rho_c, _ = spearmanr(ref["birlesik_puan"], carp_df["birlesik_puan"])
carp_top14 = set(carp_sorted.head(14)["h3_id"])
ov_c = len(ref_top14 & carp_top14)
print(f"Carpimsal surum <-> Referans: Spearman rho={rho_c:.4f} | en zayif 14 ortusmesi={ov_c}/14 (%{ov_c/14*100:.1f})")

print("\n=== 4. REFERANS CSV STANDART SAPMALARI (n=69) ===")
print(f"sel_puan   : std(ddof=1)={ref['sel_puan'].std(ddof=1):.4f} | std(ddof=0)={ref['sel_puan'].std(ddof=0):.4f}")
print(f"erisim_puan: std(ddof=1)={ref['erisim_puan'].std(ddof=1):.4f} | std(ddof=0)={ref['erisim_puan'].std(ddof=0):.4f}")
