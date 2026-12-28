# ADS-B veri kaynakları, Türk hukuku ve ucuz donanım (Ankara, sabit gökyüzü kamerası)

Tüm erişimler: 2026-12-28. **[T]** = sayfa/metin ilgili bölümüyle okundu ("tam okundu"; uzun belgelerde yalnız ilgili maddeler, web sayfaları çoğunlukla özetleyici araçla). **[S]** = yalnız arama snippet'i. **Bu notlar hukuki danışmanlık değildir.**

## 1. ADS-B kaynakları ve lisanslar

### Takeaway
Açık depoda türetilmiş sonuç ve küçük örnek yayımlamaya açıkça izin veren tek kaynak adsb.lol (ODbL 1.0). OpenSky ve adsb.fi kısıtlayıcıdır.

### Cited Findings
**adsb.lol**
- API ve tüm açık veri ODbL v1.0. Canlı uç nokta: `https://api.adsb.lol/v2/point/{lat}/{lon}/{radius}` (yarıçap ≤250 NM); ayrıca `/v2/closest/...`, `/v2/hex/{hex}`, `/v2/mil`, `/1/trace/recent/{hex}`, `/1/trace/full/{hex}`. [T] — [OpenAPI](https://api.adsb.lol/api/openapi.json)
- Kendi denemem (`/v2/point/39.93/32.85/100`, 11:30 UTC): HTTP 200, anahtar gerekmedi; başlık `x-ratelimit-limit: 500, 500;w=86400` (günde 500 istek). 23 uçağın 23'ünde `seen_pos` ve `nac_p`, 21'inde `alt_geom` vardı. [T] — [canlı sorgu](https://api.adsb.lol/v2/point/39.93/32.85/100)
- Limitlerin yüke göre dinamik olduğu, ileride besleyicilere verilen anahtar gerekebileceği belirtiliyor. [S] — [adsblol/api](https://github.com/adsblol/api)
- Geçmiş veri: günlük GitHub release, ODbL 1.0; içerik gzip'li readsb JSON (`traces/` uçak başına, `heatmap/`). Bölünmüş parçalar `cat ... | tar -xf -` ile açılır. [T] — [Historical data](https://www.adsb.lol/docs/open-data/historical/)
- 2026 deposu `adsblol/globe_history_2026`. 2026.12.27 release'leri [T] — [GitHub API](https://api.github.com/repos/adsblol/globe_history_2026/releases):
  - `v2026.12.27-planes-readsb-prod-0.tar.aa` (2.000.000.000 B) + `.tar.ab` (1.480.641.536 B)
  - `v2026.12.27-planes-readsb-staging-0.tar.aa` (2.000.000.000 B) + `.tar.ab` (1.535.190.016 B)
  - `v2026.12.27-planes-readsb-mlatonly-0.tar` (1.177.093.632 B)
  - İndirme kalıbı: `https://github.com/adsblol/globe_history_2026/releases/download/v2026.12.27-planes-readsb-prod-0/v2026.12.27-planes-readsb-prod-0.tar.aa`
- Trace kaydı: zaman ofseti, enlem, boylam, irtifa (ft), yer hızı, iz, bayraklar (1=bayat konum, 8=geometrik irtifa), dikey hız, uçak nesnesi, kaynak tipi, geometrik irtifa. `seen_pos` = konumun kaç saniye önce güncellendiği; `alt_geom` = WGS84 elipsoidine göre. [T] — [readsb README-json](https://github.com/wiedehopf/readsb/blob/dev/README-json.md)
- ODbL özeti: atıf zorunlu; uyarlanmış veritabanı kamuya kullanılırsa ODbL ile paylaşılır; "produced work"e atıf gerekir. [T] — [ODbL summary](https://opendatacommons.org/licenses/odbl/summary/)

**OpenSky**
- Günlük kredi: anonim 400, kayıtlı 4.000, aktif besleyici 8.000; `/states/all` 1–4 kredi. Çözünürlük anonim 10 sn, kimlikli 5 sn. Yalnız OAuth2 client credentials (token 30 dk). Geçmiş state ≤1 saat. `time_position`, `geo_altitude`, `position_source` alanları var. [T] — [REST docs](https://openskynetwork.github.io/opensky-api/rest.html)
- Lisans (Zenodo'daki kopya): kâr amacısız araştırma/eğitim vb.; veri setleri üçüncü kişilere dağıtılamaz; yayında uçak kimlikleri ve sensör konumları anonimleştirilir, yayın linki OpenSky'a verilir, atıf yapılır. [T] — [LICENSE.txt](https://zenodo.org/records/6325961/files/LICENSE.txt?download=1)

**Diğerleri**
- adsb.fi: yalnız kişisel, ticari olmayan kullanım; satış/lisanslama yok; atıf+link; 1 istek/sn; `/v3/lat/[lat]/lon/[lon]/dist/[dist]`. [T] — [adsb.fi opendata](https://raw.githubusercontent.com/adsbfi/opendata/main/README.md)
- airplanes.live: 1 istek/sn, `/point/...` ≤250 NM, "Non-Commercial Use". [S] — [API guide](https://airplanes.live/api-guide)
- ADS-B Exchange: izinsiz toplu yeniden satış/dağıtım yok; ticari kullanım yazılı izinli. [S] — [Commercial Usage](https://adsbexchange.com/?p=19798). Eski kullanım koşulları adresi JETNET'e yönleniyor (301). [T] — [yönlendirme](https://www.adsbexchange.com/terms-of-use/)

### Inferences
- Depoya yalnız adsb.lol kaynaklı küçük örnek koyun: `LICENSE-DATA` (ODbL 1.0) + "Contains data from adsb.lol, ODbL". Kod lisansı ayrı tutulmalı.
- OpenSky/adsb.fi ham verisini depoya koymayın.
- 500 istek/gün sürekli kayda yetmez (≈173 sn'de bir). Kısa gözlem pencereleri, trace indirmesi veya kendi alıcısı gerekir.

### Gaps
- OpenSky'ın güncel koşul sayfası 403 verdi; Zenodo kopyası eski olabilir.
- FlightRadar24 koşul metnine erişemedim (403); hükmünü doğrulayamadım. Veri kaynağı yapmayın.
- airplanes.live tam koşulları bulamadım (GitHub doküman adresi 404).

## 2. Doğruluk, gecikme, irtifa, GNSS karışması

### Takeaway
En büyük hata terimi zamanlamadır: konumun yaşı (`seen_pos`) hesaba katılmalı. Ankara FIR Aralık 2026'da EASA'nın GNSS karışma sıralamasında 1. sırada.

### Cited Findings
- Chicago STARS kaydında 40 uçakta telafi edilmemiş gecikme ortalaması ±50 ms'den küçük; UTC'ye kenetli olmayan raporlar DO-260B bütçesinde (−200/+400 ms). Aynı rapor, gecikme kaynaklı hata nedeniyle bildirilen NACp'nin gerçek doğruluğu yansıtmayabileceğini, STARS'ın NACp'yi 8 ile sınırladığını söylüyor. Kullanılan veride NACp 8–11. [T] — [George vd., arXiv 2008.06352](https://arxiv.org/pdf/2008.06352)
- NACp, yatay konumun %95 güvenle doğruluğunu belirtir. [S] — [TC AC 500-029](https://tc.canada.ca/en/aviation/reference-centre/advisory-circulars/advisory-circular-ac-no-500-029)
- ABD kuralı EPU < 0,05 NM (≈93 m) ister (NACp 8). [S] — [14 CFR 91.227](https://www.law.cornell.edu/cfr/text/14/91.227)
- Barometrik–geometrik irtifa farkları büyüktür (Avusturya, 24 saatlik veri). [S] — [Puhr, 2022](https://mdpi.com/2673-4591/28/1/8)
- Canlı sorgumda örnek: THY8PR `alt_baro` 33000, `alt_geom` 32550 ft (450 ft ≈137 m fark), `nac_p` 9, `seen_pos` 0,59 sn; başka bir uçakta `seen_pos` 37 sn. [T] — [canlı sorgu](https://api.adsb.lol/v2/point/39.93/32.85/100)
- EASA sayfası, 09/12/2026 listesi: LTAA (Ankara) 7 ve 30 günlükte 1. sırada; LTAA için spoofing işareti **yok**. [T] — [EASA](https://www.easa.europa.eu/en/domains/air-operations/global-navigation-satellite-system-outages-and-alterations)
- İkincil kaynak, 23/09/2026 için Ankara #1, İstanbul #8 ve ikisinde de spoofing bildirildiğini yazıyor; güncel EASA tablosuyla spoofing konusunda farklı (tarih farkı olabilir). [T] — [MapAtlas](https://mapatlas.eu/blog/gps-jamming-spoofing)

### Inferences
- 250 m/s hızda 1 sn zaman hatası = 250 m; 10 km'de ≈25 mrad (0,36 mrad/px kamerada ≈69 px). `seen_pos` ile konum zamanına kaydırın, hız/iz ile ileri taşıyın; `seen_pos` > 2 sn kayıtları eleyin. 50 ms ≈12 m ≈3 px.
- Projeksiyonda `alt_geom` kullanın (elipsoit/jeoit farkını düzeltin); `alt_baro` yedek.
- `nac_p` ≥8 ve `nic` ≥7 filtresi; karışma dönemlerinde `nac_p` düşüşlerini ayrıca kaydedin. Spoofing'de yüksek NACp de yanıltabilir; görüntü artıkları (residual) kontrol olmalı.

### Gaps
- NACp dağılımı için Türkiye'ye özgü istatistik bulamadım.
- DO-260B NACp→EPU tam tablosunu bu oturumda doğrulayamadım ([AC 20-165B](https://www.faa.gov/documentlibrary/media/advisory_circular/ac_20-165b.pdf) Ek'e bakılmalı).
- DHMİ/resmî Türk açıklaması bulamadım.

## 3. Kendi RTL-SDR alıcısı

### Takeaway
Yaklaşık 35–50 USD'ye API limitinden bağımsız, yerel zaman damgalı ham veri sağlar.

### Cited Findings
- RTL-SDR Blog V4L: 37,95 USD (antenli 47,95); V3: 34,95–39,95 (antenli 44,95–49,95); V4 üretimden kalkmış (EOL). Sayfa tarihsiz. [T] — [rtl-sdr.com](https://www.rtl-sdr.com/buy-rtl-sdr-dvb-t-dongles/)
- readsb JSON `seen_pos`, `nic`, `nac_p`, `rc`, `alt_geom` verir. [T] — [readsb](https://github.com/wiedehopf/readsb/blob/dev/README-json.md)

### Inferences
- Yarar: düşük/ölçülebilir gecikme (mesaj varış zamanı kendi saatinizde), ham mesaj kaydı, istek limiti yok. Bilgisayar saati NTP ile (kamera ile aynı saat) tutulmalı. NACp/NIC agregatörlerde de var; asıl kazanç zamanlama.
- Kendi alıcınızın kaydı agregatör lisans kısıtlarından bağımsızdır (hukuki paylaşım soruları ayrıca, bkz. 4).

### Gaps
- Türkiye satış fiyatı/gümrük maliyeti bulamadım. Agregatör uçtan uca gecikmesi için ölçülmüş değer bulamadım.

## 4. Türk hukuku (hukuki danışmanlık değildir)

### Takeaway
Yalnız alıcı cihaz frekans tahsisinden muaf, fakat haberleşme gizliliği/kişisel veri yükümlülükleri sürer. Askeri yasak bölgelerde görüntü alma yasak; kamerayı bu tür alanlardan uzak tutun.

### Cited Findings
- Alıcı telsiz: frekans tahsisi gerektirmeyen yalnız-alıcı cihazlar, Teknik Ölçütler'i karşılarsa tahsisten muaf; muafiyet gizlilik/kişisel veri yükümlülüklerini kaldırmaz. İstisna: yasak bölgelerde yabancılar (EHK md. 45). [T] — [BTK](https://www.btk.gov.tr/frekans-tahsisinden-muaf-telsiz-cihaz-ve-sistemleri)
- 5809 md. 37: frekans tahsisi gerektiren cihaz kullanıcıları izin/ruhsat almak zorunda; md. 45 yasak bölgedeki yabancıların alıcıları için Genelkurmay müsaadesi. [T] — [5809](https://www.mevzuat.gov.tr/MevzuatMetin/1.5.5809.pdf)
- KVKK md. 28/1-a: üçüncü kişilere verilmemek ve veri güvenliğine uyulmak kaydıyla gerçek kişinin tamamen kendisi veya aynı konutta yaşayan aile fertleriyle ilgili faaliyetleri kapsam dışı. md. 28/1-c bilimsel/sanat amaçlı istisna, özel hayat ve kişilik hakları ihlal edilmemek kaydıyla. [T] — [6698](https://www.mevzuat.gov.tr/MevzuatMetin/1.5.6698.pdf)
- KVKK'nın 2026 apartman kamerası duyurusu mahremiyet beklentisini vurgular. [S] — [KVKK](https://www.kvkk.gov.tr/Icerik/8769/apartmanlarda-guvenlik-kamerasi-sistemi-kullaniminda-dikkat-edilecek-hususlara-dair-kamuoyu-duyurusu)
- 2565 md. 7/1-e: 1. derece kara askeri yasak bölgesinin fotoğraf/filmini çekmek, harita/kroki, not alma vb. izinsiz yasak. md. 9/h: 2. derece bölgede, bölge içindeki askeri tesislerin ve bölgeden 1. derece bölgelerin fotoğraf/filmini çekmek de yasak. [T] — [2565](https://www.mevzuat.gov.tr/MevzuatMetin/1.5.2565.pdf)
- İHA (kamera sabitse gerekmez): yeni SHT-İHA. M0: 500 g–4 kg; 500 g altı "Basit İHA" değilse M0 kuralları; Basit İHA kayıt/lisanstan muaf. Basit İHA dışında tüm kullanıcılar İHATTYS'e kayıt olmalı (md. 11). Yeşil bölge dışı her yer "kısıtlanmış bölge" (md. 12). Mevcut araçlar için kayıt son tarihi 31/07/2027; yeni alınanlarda edinim anında. [T] — [SHT-İHA 2026](https://web.shgm.gov.tr/documents/sivilhavacilik/files/SHT-IHA2026.pdf)
- SHGM mevzuat listesinde yayım tarihi 30/07/2026. [S] — [SHGM duyuru](https://web.shgm.gov.tr/tr/genel-duyurular/7645-insansiz-hava-araci-sistemleri-talimati-sht-iha-yayimlanmistir)

### Inferences
- ADS-B yayını şifresiz havacılık gözetim yayınıdır; yine de "dinlemek serbesttir" diyen resmî ADS-B'ye özgü bir metin yoktur elimde. Temkinli yol: kişisel/araştırma amaçlı alım, uçak kimliklerini (hex, tescil; özel uçaklar kişiye bağlanabilir) yayında anonimleştirme.
- Kamera dar açıyla gökyüzüne baksın; pencere, balkon, sokak, komşu girmesin; girerse maskeleyin ve ham videoyu yayımlamayın. Açık depoya paylaşım md. 28/1-a istisnasını zayıflatır.
- Ankara'da askeri tesis/hava üssü görüş alanında olmamalı; askeri uçak görüntülerini yayımlamaktan kaçının.

### Gaps
- ADS-B/1090 alımına özgü BTK metni bulamadım. Teknik Ölçütler [PDF](https://www.btk.gov.tr/s3/web-btk-site/7708c26c-5161-4919-8b3d-daa31d4ac8fb/2026/03/0965cb2b-c346-4626-85f6-fa06fb722be5.pdf) okunmadı. [S]
- Ev tipi gökyüzü kamerasına özgü KVKK Kurul kararı bulamadım. Ankara'daki yasak bölge sınırlarının listesini bulamadım.

## 5. Donanım

### Takeaway
36 m kanat açıklığı 10 km'de ≈10 px için IFOV ≤0,36 mrad yeter; IMX477'de ≈4,3 mm lens. İlk deneme için eldeki telefon yeterli olabilir.

### Cited Findings
- HQ Camera (IMX477): 4056×3040, 1,55 µm, 6,287×4,712 mm, C/CS veya M12. Global Shutter (IMX296): 1456×1088, 3,45 µm, 60 fps. [T] — [Raspberry Pi docs](https://www.raspberrypi.com/documentation/accessories/camera.html)
- HQ Camera fiyatı ~55 USD (lens hariç). [S] — [PiShop](https://www.pishop.us/product/raspberry-pi-hq-camera-cs/)
- Jetson Orin Nano Super kit Temmuz 2026'da 249→399 USD. [T] — [CNX Software](https://www.cnx-software.com/2026/07/22/nvidia-increases-the-price-of-jetson-modules-and-devkits-by-up-to-101/)

### Inferences
- Hesap: açı = 36/10000 = 3,6 mrad; f = 10 × piksel / 3,6 mrad. Kanat tam yandan görülürse ve merkezî geometride geçerlidir; eğik mesafe/bakış açısı, bulanıklık, Bayer ve pus payı için 2× marj alın.

| Sensör | f (10 px) | Öneri | Yatay FOV |
|---|---|---|---|
| IMX477 (tam çözünürlük) | 4,3 mm | 6 mm (≈14 px) veya 16 mm (≈37 px) | 55° / 22° |
| IMX296 | 9,6 mm | 12 mm (≈12 px) | 23° |

- Telefon: 4000 px genişlik, ~70° FOV → ≈0,35 mrad/px, yani ≈10 px; 2–3× tele ile rahat. 4K videoda piksel birleştirme/kırpma değişebilir.
- Rolling shutter: satırlar farklı anda pozlanır; küçük hedefte bozulma az, ama kare zaman damgasına satır okuma ofseti eklenmeli veya global shutter seçilmeli. Telefon dosya zamanları güvenilmezdir; başlangıçta ekranda NTP saatini kaydederek eşleyin. USB/IP kameralarda tampon gecikmesi değişken olabilir; IP kamera ilk deney için önerilmez.
- İlk test: tripod + telefon + adsb.lol sorgusu/trace (0 TL). Sonra RTL-SDR (~40–50 USD), sonra Pi + HQ + 6–16 mm lens. Jetson gereksiz; analiz mevcut PC'de çevrimdışı yapılır.

### Gaps
- Türkiye fiyatları, lens fiyatları, USB/IP kamera modelleri ve telefon/IMX477 satır okuma süreleri için kaynak toplamadım/bulamadım.
