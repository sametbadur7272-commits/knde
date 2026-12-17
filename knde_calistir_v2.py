# -*- coding: utf-8 -*-
"""KNDE - 69 Hücre Puanlama, Duyarlılık, Belirsizlik Bandı ve Harita Tek Giriş Betiği (v2)."""
import argparse
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser(description="KNDE v2 tek giriş betiği")
parser.add_argument("--cikti-klasoru", default=os.path.join(BASE_DIR, "knde_calistir_ciktilari_v2"), help="Çıktı klasörü")
args = parser.parse_args()

OUT_DIR = args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)

STEPS = [
    "knde_puanlama_referans_v2.py",
    "knde_duyarlilik_ve_h1_v2.py",
    "knde_belirsizlik_ve_carpimsal_v2.py",
    "knde_harita_uretim_v2.py",
]


def main():
    for script in STEPS:
        path = os.path.join(BASE_DIR, script)
        print(f"[CALISTIRILIYOR] {script}")
        res = subprocess.run([sys.executable, path, "--cikti-klasoru", OUT_DIR], check=False)
        if res.returncode != 0:
            raise RuntimeError(f"Betik hata ile sonlandı: {script} (kod={res.returncode})")
    print("[TAMAMLANDI] Tüm adımlar başarıyla çalıştırıldı.")


if __name__ == "__main__":
    main()
