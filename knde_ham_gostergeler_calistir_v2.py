# -*- coding: utf-8 -*-
"""KNDE - Yeşil Örtü ve Isı Ham Göstergeleri Tek Giriş Betiği (v2)."""
import argparse
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

parser = argparse.ArgumentParser(description="KNDE ham göstergeler v2")
parser.add_argument("--cikti-klasoru", default=os.path.join(BASE_DIR, "knde_ham_ciktilari_v2"), help="Çıktı klasörü")
args = parser.parse_args()

OUT_DIR = args.cikti_klasoru
os.makedirs(OUT_DIR, exist_ok=True)


def main():
    path = os.path.join(BASE_DIR, "knde_yesil_isi_uret_v1.py")
    print("[CALISTIRILIYOR] knde_yesil_isi_uret_v1.py")
    res = subprocess.run([sys.executable, path, "--cikti-klasoru", OUT_DIR], check=False)
    if res.returncode != 0:
        raise RuntimeError(f"Betik hata ile sonlandı: knde_yesil_isi_uret_v1.py (kod={res.returncode})")
    print("[TAMAMLANDI] Ham göstergeler v2 başarıyla üretildi.")


if __name__ == "__main__":
    main()
