# CD — Açık kaynak projeler ve veri setleri (yer kamerası + ADS-B)

Tüm kontroller **2026-12-28** tarihinde yapıldı. Doğrulama etiketleri: **[LIST]** HTTPS ile anonim listeleme, **[İND]** GET/Range/HEAD ile dosya yanıtı, **[API]** GitHub/Zenodo/HF API (tarih = `pushed_at`, yani son push), **[RAW]** depo dosyası okundu, **[WEB]** sayfa okundu, **[ARAMA]** yalnız arama özeti (zayıf kanıt).

## 1. Açık kaynak projeler

### Takeaway
En yakın hazır örnekler IQTLabs SkyScan (arşivli) ve cpaczek/skylight (ADS-B ile PTZ yönlendirme). Algılama/takip için SAHI, roboflow/trackers, Stone Soup doğrudan kullanılabilir. AirTrack'in kodunu bulamadım.

### Cited Findings

| Proje | Lisans | Son push [API] | Kalite / yeniden kullanılacak parça |
|---|---|---|---|
| [CroatianMeteorNetwork/RMS](https://github.com/CroatianMeteorNetwork/RMS) | GPL-3.0 | 2026-12-28 | Aktif, 230★. Sabit kamera astrometrik kalibrasyonu (yıldızlarla az/el). GPL'e dikkat |
| [AllskyTeam/allsky](https://github.com/AllskyTeam/allsky) | MIT | 2026-12-28 | 1665★. 7/24 yakalama, pozlama yönetimi |
| [IQTLabs/SkyScan](https://github.com/IQTLabs/SkyScan) | Apache-2.0 | 2024-07-08, **arşivli** | 426★. ADS-B → kamera pan/tilt geometrisi |
| [IQTLabs/edgetech-axis-ptz-controller](https://github.com/IQTLabs/edgetech-axis-ptz-controller) | Apache-2.0 | 2026-02-09 | PTZ hız tabanlı kontrol |
| [cpaczek/skylight](https://github.com/cpaczek/skylight) | MIT | 2026-10-17 | 3519★. Gecikme telafili ADS-B öngörüsü + görsel kilitlenme (YOLOX-Nano) [ARAMA, API] |
| [Naman0204/skywatch](https://github.com/Naman0204/skywatch) | MIT | 2026-11-02 | 0★. Kameradan algılama + isteğe bağlı ADS-B eşleme; olgunluk düşük |
| [cnelson/maho](https://github.com/cnelson/maho) | Unlicense | 2018-09-04 | ONVIF PTZ kavram kanıtı, eski |
| [castacks/TartanAviation](https://github.com/castacks/TartanAviation) | BSD-3 (kod) | 2026-10-22 | **ADS-B kayıt, video tetikleme, dataloader** (`adsb/`, `vision/recording/`) [RAW] |
| [pdima/airborne_tracking_winning_solution](https://github.com/pdima/airborne_tracking_winning_solution) | NOASSERTION | 2026-03-04 | AOT yarışması kazanan çözümü; lisans belirsiz |
| [amazon-science/siam-mot](https://github.com/amazon-science/siam-mot) | Apache-2.0 | 2024-04-03 | AOT temel modeli ([AOT kayıt dosyası](https://raw.githubusercontent.com/awslabs/open-data-registry/main/datasets/airborne-object-tracking.yaml) buna bağlantı veriyor) |
| [obss/sahi](https://github.com/obss/sahi) | MIT | 2026-12-28 | Dilimli çıkarım: 2448×2048'de küçük hedef |
| [roboflow/trackers](https://github.com/roboflow/trackers) | Apache-2.0 | 2026-12-28 | Aktif takip kütüphanesi |
| [FoundationVision/ByteTrack](https://github.com/FoundationVision/ByteTrack) | MIT | 2024-06-19 | İlişkilendirme fikri; bakım yavaş |
| [tryolabs/norfair](https://github.com/tryolabs/norfair) | BSD-3 | 2025-04-30 | Nokta tabanlı hafif takip (birkaç piksellik hedefe uygun) |
| [dstl/Stone-Soup](https://github.com/dstl/Stone-Soup) | MIT | 2026-12-18 | Kalman/JPDA, görsel iz ↔ ADS-B füzyonu |
| [andrewssobral/bgslibrary](https://github.com/andrewssobral/bgslibrary) | MIT | 2026-12-04 | Arka plan çıkarma (hareket tabanlı taban çizgisi) |

Hareket tabanlı küçük hedef, yalnız [ARAMA] (GitHub API sınırına takıldı; lisans ve tarih doğrulanmadı): [YOLOMG](https://github.com/Irisky123/YOLOMG), [Purdue U2U](https://github.com/jingliinpurdue/Fast-and-Robust-UAV-to-UAV-Detection-and-Tracking), [frame dynamics takipçisi](https://github.com/facias914/A-Simple-Detector-is-a-Strong-Tracker).

Galileo Project: 8 LWIR kameralı gökyüzü dizisi, YOLO + SORT, ADS-B ile kalibrasyon; ADS-B'li uçaklarda %41 kabul oranı ([arXiv 2411.07956](https://arxiv.org/abs/2411.07956), [ARAMA]). Kod deposu bulamadım.

[AirTrack makalesi](https://arxiv.org/abs/2209.12849): 700 m'ye kadar %95'ten fazla izleme olasılığı [ARAMA]. Kod bulamadım.

### Inferences
- Mimari: ADS-B→az/el projeksiyonu (SkyScan/skylight mantığı) + sabit kamera kalibrasyonu (RMS yaklaşımı) + hareket adayı (frame farkı) + SAHI/küçük YOLO + Stone Soup ilişkilendirme.

### Gaps
- "SkyCam" adlı ilgili bir depo bulamadım.
- `pushed_at` son commit ile birebir aynı olmayabilir.

## 2. Veri setleri

### Takeaway
Amaca en uygun set **TartanAviation** (sabit yer kamerası + eşzamanlı ADS-B + menzil), ancak **veri sunucusu bugün yanıt vermiyor**. Bugün indirilebilenlerin en iyisi **AOT** (görünür, uzak uçak, menzilli; fakat havadan kamera).

### SIRALAMA (amaç: sabit yer kamerası, görünür ışık, uzak uçak, ADS-B; 5–30 GB; 8 GB GPU)

| # | Set | Uygunluk | Bugün erişim | Neden |
|---|---|---|---|---|
| 1 | TartanAviation | En iyi | **KAPALI (zaman aşımı)** | Yer, RGB, ADS-B, menzil, CC BY 4.0 |
| 2 | AOT | Çok iyi | **AÇIK** | Uzak uçak (medyan ~6 px genişlik), menzil; kamera havada, gri |
| 3 | Svanström | Orta | AÇIK | Yer, görünür+IR, Airplane sınıfı; 640×512; ADS-B yok |
| 4 | GVCCS | Orta-düşük | AÇIK | Sabit tüm gökyüzü kamerası, uçuş eşlemeli; hedef iz (contrail), uçak kutusu değil |
| 5 | LRDDv2/v3 | Düşük-orta | v2 beklemede | Menzilli uzak drone; uçak değil |
| 6 | NPS / FL-Drones | Düşük | Kısmen | Havadan drone |
| 7 | Drone-vs-Bird | Düşük | Sözleşme ister | Drone/kuş |
| 8 | MMAUD, Anti-UAV410, CST | Düşük | Değişken | Drone, kısa menzil ve/veya yalnız IR |

### Cited Findings

#### TartanAviation
- KAGC havalimanında sabit kameralar: 550 video, ~3,1M görüntü, 888.382 kutu, 239 uçak, 3,5 TB (tüm kareler PNG ~22 TB). ADS-B 2 GB. Veri CC BY 4.0, kod BSD-3 — [README](https://raw.githubusercontent.com/castacks/TartanAviation/main/README.md) [RAW]
- Sony IMX264, 2448×2048, 24 fps; etiket: AirTrack önerisi → ADS-B projeksiyonuyla 100 px filtre → elle doğrulama. Kayıt 8 km çitle tetiklenir, yalnız gündüz — [PMC11926361](https://pmc.ncbi.nlm.nih.gov/articles/PMC11926361/) [WEB]
- Video başına `.mp4`, `_sink/<n>.label` (`x1 y1 x2 y2 index distance manufacturer model type`), `_sink_adsb.pkl` (ICAO24→iz), `_acft_sink.pkl`. README görselinde menzil "nm" ile gösteriliyor; `distance` birimini doğrulamadım — [README](https://github.com/castacks/TartanAviation) [RAW]
- Kısmi indirme: video başına bir zip (`<video_name>.zip`); `Sample` 2,0 GB (tek video); hava durumu/görüş filtreleri; `--dry_run`; kaldığı yerden devam — [download.py](https://raw.githubusercontent.com/castacks/TartanAviation/main/vision/download.py), [ta_download.py](https://raw.githubusercontent.com/castacks/TartanAviation/main/ta_download.py) [RAW]
- **Erişim:** `airlab-cloud.andrew.cmu.edu:8080` (128.237.74.20) curl, Python ve WebFetch ile zaman aşımı [İND]. [Açık issue (2026-12-25)](https://github.com/castacks/TartanAviation/issues/14) 23 Aralık'tan beri iki ağdan erişilemediğini söylüyor. Haftalık [kontrol işi](https://github.com/castacks/TartanAviation/actions) 14 Aralık'ta başarılı, 21 Aralık'ta başarısız [API]. Yanıt/yorum görmedim.
- Ayna: HF'de yalnız ADS-B/ses türevleri gördüm ([arama API](https://huggingface.co/api/datasets?search=tartanaviation)); görüntü aynası bulamadım. [KiltHub](https://kilthub.cmu.edu/articles/code/TartanAviation_A_Multi-Modal_Dataset_for_Aviation_Applications/25639599) yalnız betik paketi [ARAMA].

Sunucu dönünce (**URL'ler koddan alındı, yanıt verdiği doğrulanmadı**):
```sh
git clone https://github.com/castacks/TartanAviation.git && cd TartanAviation
python vision/download.py --option Sample --dry_run
python vision/download.py --option Sample --save_dir D:/data/ta          # 2,0 GB
python vision/download.py --option Weather_Type --weather Mist --dry_run  # 2 video
python adsb/download.py --option Processed --location kagc               # ~607 MB (iki havalimanı toplamı olabilir)
# tek video:
curl -C - -O "https://airlab-cloud.andrew.cmu.edu:8080/swift/v1/AUTH_ac8533a83cff4d48bc8c608ad222d330/tartanaviation-vision/1_2023-02-22-15-21-49.zip"
```
Kare çıkarırken `--extract_frames` yerine ffmpeg ile seyrek örnekleme yapın (etiket numarası 2'den başlar, 24 fps). Bazı zip'ler Deflate64; `unzip` gerekir.

#### AOT (Amazon Airborne Object Tracking)
- Anonim listeleme çalışıyor: [kök](https://airborne-obj-detection-challenge-training.s3.amazonaws.com/?list-type=2&delimiter=/) [LIST]
- Anahtar düzeni [LIST]:
  - `part{1,2,3}/ImageSets/groundtruth.json` (455 / 462 / 452 MB), `groundtruth.csv` (312 / 315 / 320 MB), `valid_encounters_maxRange700_maxGap3_minEncLen30.{json,csv}` (json 10,2 / 10,1 / 3,3 MB)
  - `part{n}/Images/<flight_id>/<zaman_ns><flight_id>.png`
  - Örnek: `part1/Images/0001ba865c8e410e88609541b8f55ffc/15549773493822188340001ba865c8e410e88609541b8f55ffc.png`
- Uçuş sayısı: part1 1311, part2 1312, part3 1531 (toplam 4154). Örneklenen 15 uçuş: ~1199 kare, 2,6–3,3 GB/uçuş [LIST]. Tahmini grup boyutu ≈4 / 4 / 4,6 TB (hesap, ölçüm değil).
- 2448×2048, 8-bit gri PNG; CDLA-Permissive-1.0; tüm set 4.943 uçuş, 5,9M+ görüntü, 3,3M+ kutu — [kayıt YAML](https://raw.githubusercontent.com/awslabs/open-data-registry/main/datasets/airborne-object-tracking.yaml) [RAW]; örnek PNG'de boyut/bit derinliği doğrulandı [İND]
- CSV sütunları: `time, flight_id, img_name, frame, id, range_distance_m, is_above_horizon, size_width, size_height, gt_left, gt_top, gt_right, gt_bottom` [İND]. Sınıflar `id` önekinden: Airplane, Helicopter, Drone, Bird, Flock, Airborne.
- part1 CSV'nin ilk 9 MB'ı (39 uçuş, 28.843 kutu; rastgele örnek değil): genişlik p10/medyan/p90 = 6/6/20 px, yükseklik 6/6/16 px; menzil 13.553 kutuda var, medyan 1492 m, p90 3661 m [İND].
- Kamera havadaki platformda (AirTrack İHA'dan algılama bağlamında bu seti kullanıyor, [arXiv 2209.12849](https://arxiv.org/abs/2209.12849)). ADS-B yok.

Komutlar (`aws` CLI bu makinede kurulu değil; curl ile):
```sh
B=https://airborne-obj-detection-challenge-training.s3.amazonaws.com
curl -C - -o groundtruth.csv $B/part1/ImageSets/groundtruth.csv      # 312 MB
curl "$B/?list-type=2&prefix=part1/Images/0001ba865c8e410e88609541b8f55ffc/"
# aws kurulursa (tam uçuş ~3 GB; bu komutu çalıştırmadım):
aws s3 sync --no-sign-request s3://airborne-obj-detection-challenge-training/part1/Images/<flight_id> ./Images/<flight_id>
```
5–30 GB için tam uçuş yalnız 2–10 uçuş demek (çeşitlilik çok düşük). Seyrek kare indirmek daha iyi. Aşağıdaki betik küçük ölçekte (3 kare) çalıştırıldı:
```python
import csv, urllib.request, pathlib, concurrent.futures as cf
B='https://airborne-obj-detection-challenge-training.s3.amazonaws.com/part1/'
GT=pathlib.Path('aot/groundtruth.csv'); OUT=pathlib.Path('aot/Images')
LIMIT_GB=10; EVERY=5
if not GT.exists():
    GT.parent.mkdir(parents=True,exist_ok=True)
    urllib.request.urlretrieve(B+'ImageSets/groundtruth.csv',GT)
keys={}; n=0
for r in csv.DictReader(open(GT,encoding='utf8')):
    if r['gt_left'] and r['id'].startswith(('Airplane','Helicopter')):
        if n%EVERY==0: keys[(r['flight_id'],r['img_name'])]=1
        n+=1
keys=list(keys)[:int(LIMIT_GB*1e9/2.6e6)]
def get(k):
    p=OUT/k[0]/k[1]
    if not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        tmp=p.with_suffix('.part')
        urllib.request.urlretrieve(B+f'Images/{k[0]}/{k[1]}',tmp); tmp.replace(p)
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(get,keys))
print(len(keys),'kare')
```
Not: 10 GB ≈ 3800 kare; `[:limit]` ilk uçuşlara yığılır, eğitimde uçuşlar arasında karıştırın ve train/val'i uçuş bazında ayırın.

#### Svanström (yer konuşlu drone algılama)
- 285 görünür + 365 IR video (.mp4 + MATLAB .mat etiket), 90 ses; sınıflar Airplane, Bird, Drone, Helicopter — [GitHub](https://github.com/DroneDetectionThesis/Drone-detection-dataset) [RAW; zip dizini İND]
- Tümü ~311 MB; [Zenodo zip](https://zenodo.org/api/records/5500576/files/DroneDetectionThesis/Drone-detection-dataset-v1.0.0.zip/content) Range 206 verdi, sonraki denemeler zaman aşımı [İND]. GitHub raw'dan dosya bazında iniyor: [örnek](https://raw.githubusercontent.com/DroneDetectionThesis/Drone-detection-dataset/master/Data/Video_V/V_AIRPLANE_001.mp4) (200; 640×512, 2 videoda ölçüldü).
- Lisans: README "Free to download, use and edit"; GitHub lisans alanı CC0-1.0, Zenodo "other-open" [API].
- .mat etiketleri Python'da [mcos-decoder](https://github.com/bozdemir/mcos-decoder) ile okunuyor (README). Menzil etiketi görmedim.
- Komut: `git clone --depth 1 https://github.com/DroneDetectionThesis/Drone-detection-dataset.git`

#### Diğerleri
- **GVCCS:** [Zenodo 16612390](https://zenodo.org/records/16612390), `GVCCS.zip` 2,10 GB, CC BY 4.0 [API], Range 206 [İND]; tek zip (dosya bazında değil). 122 dizi, 24.228 etiketli görüntü, bir kısmı uçuş kimliğine bağlı [ARAMA; [arXiv 2507.18330](https://arxiv.org/abs/2507.18330)].
- **SIRTA contrail:** 1600 sahne, sabit kamera ([Data in Brief](https://pmc.ncbi.nlm.nih.gov/articles/PMC11870224/)) [ARAMA]; sayfa bot kontrolüne takıldı, indirme URL'si bulamadım.
- **LRDDv2:** 39.516 görüntü, 8.000+ menzilli, CDLA-v2, ABD ihracat kısıtı; erişim **beklemede** — [Drexel](https://research.coe.drexel.edu/ece/imaple/lrddv2/) [WEB]. LRDDv3 (102.532 görüntü) için yalnız [ARAMA] ([arXiv 2605.25942](https://arxiv.org/html/2605.25942)); erişimi doğrulanmadı.
- **NPS / FL-Drones:** Kutular [mwaseema/Drone-Detection](https://github.com/mwaseema/Drone-Detection/tree/main/annotations) (MIT) [RAW]. NPS videolarının indirme URL'sini bulamadım. **Purdue UAV** (FL-Drones ile aynı olduğunu doğrulamadım): [Videos.zip](https://www.datadepot.rcac.purdue.edu/bouman/data/uav/Videos.zip) 2,04 GB (206 [İND]), 50 video, 70.250 kare, GoPro (havadan), BSD-3 — [sayfa](https://charlesbouman.org/UAV_Dataset/).
- **Drone-vs-Bird:** veri kullanım sözleşmesi imzalanmalı, araştırma amaçlı — [wosdetc/challenge](https://github.com/wosdetc/challenge) [RAW]. 2021'de 77 eğitim videosu [ARAMA]. Boyut bulamadım.
- **MMAUD:** drone, çoklu sensör; [HF](https://huggingface.co/datasets/Yuan-Shenghai/MMAUD) CC BY-NC-SA 4.0, depo ~370 GB, klasör bazında kısmi indirme [API]. ADS-B yok gibi ([makale](https://arxiv.org/abs/2402.03706), [ARAMA]).
- **Anti-UAV410:** yalnız IR, 410 video, 438K+ kutu; yalnız Baidu (şifre `wfds`), Drive "N/A" — [README](https://github.com/ZhaoJ9014/Anti-UAV) [RAW]. Baidu bağlantısı yanıt vermedi [İND]. Depo MIT; veriye uygulanıp uygulanmadığını bulamadım. (Anti-UAV300 RGB+IR içerir; [Drive](https://drive.google.com/file/d/1NPYaop35ocVTYWHOYQQHn8YHsM9jmLGr/view) sayfası 200.)
- **CST Anti-UAV:** yalnız termal 640×512, 220 dizi, 240K+ kutu; çoğu hedef köşegeni ≤30 — [arXiv](https://arxiv.org/html/2507.23473v2) [WEB]; [depo](https://github.com/PCwenyue/CST-Anti-UAV) MIT, Drive/Baidu [RAW], klasör sayfası 200.

### Inferences
- Plan: (a) AOT seyrek alt küme (yalnız Airplane/Helicopter + bir miktar boş/kuş karesi, 10–20 GB) ile ön eğitim; renkli kameraya geçiş için gri-ton augmentasyonu ya da gri giriş; (b) Svanström görünür videolarla yer arka planı; (c) TartanAviation dönünce 3–5 video ile ADS-B eşleme testi; (d) kendi kamerası + ADS-B kaydı.
- 8 GB GPU: tam kareyi küçültmek 6 px hedefi yok eder; 640–960 px karolarla eğitim, SAHI ile çıkarım.
- ADS-B eşleme kodu şimdiden TartanAviation dosya biçimine göre yazılabilir.

### Gaps
- TartanAviation sunucusunun ne zaman döneceğini bulamadım; görüntü dosyalarını ve piksel hedef boyutlarını hiç inceleyemedim.
- AOT piksel istatistiği tüm set için değil.
- Yer kamerası + eşzamanlı ADS-B + görünür görüntü veren TartanAviation dışında bir set bulamadım.
