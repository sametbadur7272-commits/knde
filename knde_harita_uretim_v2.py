# -*- coding: utf-8 -*-
"""KNDE - 69 Hücre Referans, Belirsizlik Bandı ve Üst %40 Haritaları (v2)."""
import argparse
import os
import warnings
warnings.filterwarnings("ignore")

import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser(description="KNDE 69 hücre harita üretimi (v2)")
parser.add_argument("--cikti-klasoru", default=BASE_DIR, help="Çıktı klasörü")
args = parser.parse_args()

OUT_DIR = args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)

ADAY69_GPKG = os.path.join(BASE_DIR, "knde_aday_yaylacik_vrb_69_v1.gpkg")
REF_CSV = os.path.join(BASE_DIR, "knde_puanlama_referans_v1.csv")
BAND_CSV = os.path.join(BASE_DIR, "knde_belirsizlik_bandi_v1.csv")

MAP1 = os.path.join(OUT_DIR, "knde_harita_referans_v2.png")
MAP2 = os.path.join(OUT_DIR, "knde_harita_belirsizlik_v2.png")
MAP3 = os.path.join(OUT_DIR, "knde_harita_ust40_v2.png")
TABLO_UST40 = os.path.join(OUT_DIR, "knde_ust40_eslesme_v2.csv")

c69 = gpd.read_file(ADAY69_GPKG, layer="aday_69")
ref = pd.read_csv(REF_CSV)
band = pd.read_csv(BAND_CSV)

gdf = c69[["h3_id", "mahalle", "geometry"]].merge(
    ref[["h3_id", "birlesik_puan", "sel_sira", "erisim_sira"]], on="h3_id", how="left"
).merge(
    band[["h3_id", "bant_genisligi"]], on="h3_id", how="left"
)
gdf["ust40_ikisi"] = ((gdf["sel_sira"] <= 28) & (gdf["erisim_sira"] <= 28)).astype(int)

DISCLAIMER = "Not: Göreli puan, mutlak değil, doğrulanmış değil (n=69 hücre)."


def add_labels_and_north(ax, gdf_in):
    """Mahalle etiketlerini ve kuzey okunu ekler."""
    for mah in ["Yaylacık", "Vali Rahmi Bey"]:
        sub = gdf_in[gdf_in["mahalle"] == mah]
        if not sub.empty:
            pt = sub.geometry.union_all().centroid
            ax.annotate(
                mah,
                xy=(pt.x, pt.y),
                ha="center",
                va="center",
                fontsize=9,
                fontweight="bold",
                color="#0f172a",
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#94a3b8", alpha=0.8),
            )
    ax.annotate(
        "K",
        xy=(0.95, 0.94),
        xytext=(0.95, 0.86),
        xycoords="axes fraction",
        ha="center",
        va="center",
        fontsize=10,
        fontweight="bold",
        color="#0f172a",
        arrowprops=dict(arrowstyle="-|>", color="#0f172a", lw=1.5),
    )


# 1. Referans Birleşik Puan Haritası
fig, ax = plt.subplots(figsize=(7, 7), dpi=180)
gdf.plot(
    column="birlesik_puan",
    cmap="YlOrRd",
    legend=True,
    legend_kwds={"label": "Birleşik Puan (Yüksek = Zayıf)", "shrink": 0.75},
    edgecolor="#334155",
    linewidth=0.5,
    ax=ax,
)
add_labels_and_north(ax, gdf)
ax.set_title("KNDE Referans Birleşik Puan (Eşit Ağırlık)", fontsize=11, pad=10)
ax.set_axis_off()
fig.text(0.5, 0.02, DISCLAIMER, ha="center", fontsize=8.5, color="#475569")
plt.tight_layout(rect=[0, 0.04, 1, 1])
fig.savefig(MAP1, dpi=180)
plt.close(fig)

# 2. Belirsizlik Bandı (Maks - Min Sıra Aralığı) Haritasi
fig, ax = plt.subplots(figsize=(7, 7), dpi=180)
gdf.plot(
    column="bant_genisligi",
    cmap="PuBu",
    legend=True,
    legend_kwds={"label": "Sıra Aralığı (Maks - Min, 18 Sürüm)", "shrink": 0.75},
    edgecolor="#334155",
    linewidth=0.5,
    ax=ax,
)
add_labels_and_north(ax, gdf)
ax.set_title("KNDE Sıra Belirsizlik Bandı Genişliği (18 Sürüm)", fontsize=11, pad=10)
ax.set_axis_off()
fig.text(0.5, 0.02, DISCLAIMER, ha="center", fontsize=8.5, color="#475569")
plt.tight_layout(rect=[0, 0.04, 1, 1])
fig.savefig(MAP2, dpi=180)
plt.close(fig)

# 3. Sel ve Erişim İkisi Birden Üst %40 Haritası
fig, ax = plt.subplots(figsize=(7, 7), dpi=180)
gdf[gdf["ust40_ikisi"] == 0].plot(color="#e2e8f0", edgecolor="#64748b", linewidth=0.5, ax=ax)
gdf[gdf["ust40_ikisi"] == 1].plot(color="#dc2626", edgecolor="#0f172a", linewidth=0.9, ax=ax)
add_labels_and_north(ax, gdf)
p0 = mpatches.Patch(facecolor="#e2e8f0", edgecolor="#64748b", label="Diğer hücreler (n=64)")
p1 = mpatches.Patch(facecolor="#dc2626", edgecolor="#0f172a", label="Sel & Erişim üst %40 kesişimi (n=5)")
ax.legend(handles=[p1, p0], loc="lower left", fontsize=8.5, frameon=True)
ax.set_title("Sel ve Erişim İkisi Birden Üst %40 (sıra ≤ 28)", fontsize=11, pad=10)
ax.set_axis_off()
fig.text(0.5, 0.02, DISCLAIMER, ha="center", fontsize=8.5, color="#475569")
plt.tight_layout(rect=[0, 0.04, 1, 1])
fig.savefig(MAP3, dpi=180)
plt.close(fig)

# 4. Üst %40 kesişimindeki 5 hücrenin referans haritadaki değerleriyle eşleştirme tablosu
ust40_tablo = gdf[gdf["ust40_ikisi"] == 1][["h3_id", "mahalle", "birlesik_puan", "sel_sira", "erisim_sira"]].sort_values("birlesik_puan", ascending=False)
ust40_tablo.to_csv(TABLO_UST40, index=False)

print("Haritalar ve eşleşme tablosu üretildi.")
