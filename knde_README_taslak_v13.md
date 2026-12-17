# KNDE — 69 Hücreli Pilot Alan İş Akışı (Taslak v13)

## 1. Kapsam
- **Bu zincir yalnızca sel ve erişim puanını yeniden üretir; yeşil örtü ve ısı ayrı zincirdir.**
- Puanlama zinciri için ham veri indirme adımı yoktur; hazır ara dosyalar girdi olarak alınır.

## 2. Kurulum
- Python `3.12.10` ve `.venv` sanal ortamı.
- Temel kütüphaneler: `geopandas`, `numpy`, `pandas`, `scipy`, `shapely`, `rasterio`, `h3`, `matplotlib`, `Pillow`.
- Ayrıntılı sürüm kaydı: `knde_01_veri/knde_ortam_kaydi_v1.txt`.

## 3. Girdi Dosyaları
- Sabit `69` hücreli çalışma alanı: `knde_01_veri/knde_aday_yaylacik_vrb_69_v1.gpkg` (`aday_69` katmanı)
- OSM erişim ve hedef katmanları: `knde_01_veri/knde_osm_v5_erisim.gpkg` (© OpenStreetMap katkıcıları, ODbL)
- Ham OSM PBF (yeşil alan geniş kümesi için): `knde_01_veri/turkey-latest.osm.pbf`
- Yaya ağı: `knde_01_veri/knde_yaya_agi_v1.gpkg` (`kenarlar` katmanı)
- `30 m` DEM rasterı: `knde_01_veri/knde_dem_30m_5253.tif`
- Uzak ağ erişimi (ham gösterge zinciri için): Planetary Computer (`sentinel-2-l2a`, `landsat-c2-l2`)
- **Kaynak ve lisans bilgisi:** `[KARAR GEREKLİ]`

## 4. Çalıştırma Sırası (`knde_01_veri/knde_calistir_v2.py`)
Varsayılan çıktı klasörü: `knde_01_veri/knde_calistir_ciktilari_v2/` (`--cikti-klasoru` ile değiştirilebilir).
1. `knde_puanlama_referans_v2.py` $\rightarrow$ `knde_puanlama_referans_v1.csv`
2. `knde_duyarlilik_ve_h1_v2.py` $\rightarrow$ `knde_duyarlilik_*_v1.csv` (`17` sürüm) ve `knde_duyarlilik_h1_ozet_v1.csv`
3. `knde_belirsizlik_ve_carpimsal_v2.py` $\rightarrow$ `knde_belirsizlik_bandi_v1.csv` ve `knde_duyarlilik_carpimsal_v1.csv`
4. `knde_harita_uretim_v2.py` $\rightarrow$ `knde_harita_referans_v3.png`, `knde_harita_belirsizlik_v3.png`, `knde_harita_ust40_v3.png`, `knde_ust40_eslesme_v2.csv`

## 5. Ayrı Ham Gösterge Zinciri (`knde_01_veri/knde_ham_gostergeler_calistir_v2.py`)
- Puana girmeyen yeşil örtü ve ısı ham göstergeleri (`knde_yesil_isi_ham_gostergeler_v2.csv`, `README_gostergeler.txt`) `knde_ham_gostergeler_calistir_v2.py` (`knde_yesil_isi_uret_v1.py`) ile ayrı zincirde üretilir.
- **Uzak kaynak bağımlılığı (ağ erişimi gerektirir):**
  - Planetary Computer `sentinel-2-l2a`: `S2A_MSIL2A_20250831T090411_R007_T35SNC_20250831T111815` (yaz), `S2C_MSIL2A_20250210T090141_R007_T35SNC_20250210T124311` (kış)
  - Planetary Computer `landsat-c2-l2`: `LC09_L2SP_181033_20250831_02_T1` (LST)
- `lst_yaz_ort_K` hücre ölçeğinde doğrulanmadı, puana girmedi.

## 6. Sınırlılıklar
- Puanlar **görelidir**, mutlak risk veya erişim düzeyi değildir ve saha verisiyle doğrulanmamıştır.
- Kırılganlık boyutu ve resmi toplanma alanı verisi eksiktir (`hesaplanamadı, veri yok`).
- `30 m` DEM eğimi kaba ölçeklidir; `egim_yok_etkili`, eğim verisi eksik yaya ağı kenarlarına `1300 m`'den yakın hücreleri işaretler (`69` pilot hücrede `0/69`).
- Yaya süreleri **üst sınır tahminidir**; kaldırım ve yaya geçidi verisi eksik olabilir.
- Düz alanda Priority-Flood $\varepsilon = 10^{-5}$ yöntemi yapay akış yönü atar; yağmur suyu hattı ve kapatılmış dere temsil edilmez.

## 7. Lisanslar ve Atıflar
- **Kod:** MIT (`LICENSE`)
- **OpenStreetMap:** ODbL 1.0, © OpenStreetMap contributors (`https://www.openstreetmap.org/copyright`, `knde_01_veri/LICENSE_DATA.txt`)
- **Sentinel-2 L2A:** Contains modified Copernicus Sentinel data 2025
- **Landsat 9 C2 L2:** Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey
- **Copernicus DEM GLO-30:** "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved". "The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30".
- **Teslimat paketi notu:** knde_dem_30m_5253.tif teslimat paketine dahildir; kullanılmaz işaretli dosyalar hatalı ofset veya sağ şerit kayması nedeniyle paket dışındadır.
- **Tekrarlanabilirlik sınırı:** Puanlama zinciri hazır gpkg ve CSV girdilerinden tekrarlanabilir; bu girdilerin ham veriden üretimi (DEM'den HAND'e, OSM'den erişim süresine) bu pakette yeniden üretilmemiştir.

## 8. Arayüz (knde_arayuz_v8.html)
- Tek HTML dosyasıdır; genel puan (sel, erişim, bitki örtüsü eşit ağırlık `1/3`) ve ayrı sel + erişim görünümü içerir.
- Genel sıra aralığı `knde_belirsizlik_bandi_genel_v1.csv` dosyasından gelir.
- Yeşil alan ve genel puan ayrı betiklerle üretilir (yesil_puan_v1.py, genel_band_v1.py); knde_calistir_v2.py zincirinde değildir.
