# B1 — Dünya sektörü: drone algılama ve pasif optik hava gözetimi

Erişim tarihi: 2026-12-28. Kapsam: yalnız algılama/gözetim. Araştırma sınırlı sayıda arama ile yapıldı; kapsamlı pazar taraması değildir.

Okuma etiketi: **[T]** sayfa tamamen okundu; **[K]** kısmen okundu; **[A]** yalnız arama özeti görüldü, sayfa açılmadı (rapora girmeden önce doğrulanmalı). "t.y." = yayın tarihini görmedim. **İddia** = satıcı sözü; **Ölçüm** = test sonucu.

## Soru 1 — Ürünler: sensör, menzil, doğrulama, sınır

### Takeaway
Menzillerin çoğu satıcı iddiası; hedef türü ve test koşulu sıkça belirsiz. Gördüğüm en somut bağımsız ölçüm, ASSURE raporundaki Casia G (genel havacılık uçağına karşı, drone'a değil).

### Cited Findings

**Ölçüm içeren kaynaklar**
- **Iris Automation Casia G** (yer tabanlı EO, 360°, çok düğümlü). İddia (rapordaki üretici tablosu, 2022): tek düğüm ortalama 2 km, en fazla 2866 m, mesafe kestirim doğruluğu ±%15. Ölçüm: 4 düğüm, Mayıs 2023, Grumman AA-5B ve Cessna uçakları, 1,3–2,8 km; bulut tavanı 2.000 ft iken 12.000 ft'ye göre belirgin düşüş. Drone ölçümü değil. — [ASSURE Görev 5 raporu, t.y. (2026 yüklemesi)](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K]
- **SARA TASA** (pasif akustik). Ölçüm: uçakları "birkaç mil"den algıladı; hava koşulundan bağımsız; endüstri/trafik gürültüsü yanlış alarm üretti; tek düğüm yalnız yön verir, konum için en az iki düğüm gerekir. — [ASSURE raporu](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K]
- **Canadian UAVs Sparrowhawk** (X bant radar + ADS-B birleştirme). Üretici: 1 m² RCS (Cessna-172) 14 deniz miline kadar; rapor testlerin bunu doğruladığını söylüyor. Küçük drone rakamı değil. — [ASSURE raporu](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K]
- **MatrixSpace 360** (radar). İddia: küçük drone 1,1 km, küçük uçak 3 km ([MatrixSpace](https://www.matrixspace.com/use-cases/airspace-safety), t.y. [A]). ASSURE tablosunda küçük UAS 750 m tipik / >1 km, Cessna 172 2,5 km tipik; bu **üretici kaynaklı özellik tablosu**, ölçüm değil. Rapordaki tabloda etiketler karışık görünüyor. — [ASSURE raporu](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K]

**Satıcı iddiaları / ikincil kaynaklar**
- **Walaris AirScout** (EO + yapay zekâ; başka sensörlerle birleştirilebiliyor). İddia: drone'u 3.000 m'ye kadar algılama, 700 m'ye kadar sınıflandırma — [Drone Days 2026](https://drone-days.de/en/aktuelles/walaris-auf-den-drone-days-2026/) (2026) [A]. Bağımsız test bulamadım.
- **Dedrone** (RF + radar + kamera ekleri). RF-300 için 5 km'ye kadar iddia; bir inceleme sitesi sahada 1–2 km diyor (zayıf kaynak) — [bestdronefor](https://bestdronefor.com/articles/dedrone/) (t.y.) [A].
- **DroneShield** (RF, füzyon). Kendi beyanı: RF, telsiz bağı olmayan otonom/fiber drone'u göremez; kalabalık spektrum yanlış pozitifi artırabilir; EO dar görüş alanlı, sis/yağış/parlamadan etkilenir; radar küçük yavaş hedefi kuşla karıştırır; akustik gürültüde güvenilmez. — [DroneShield blog](https://www.droneshield.com/ds-discovery-blog/common-limitations-of-drone-detection-systems-and-why-layered-defense-closes-the-gaps) (22 Eylül, yıl yazmıyor) [T]
- **Robin Radar IRIS** (radar, mikro-Doppler). İddia: 5 km; uzun menzil modunda 12 km "enstrümante menzil" (ölçülmüş algılama değil); Ukrayna'da denendiği şirket beyanı. — [The Defense Post](https://thedefensepost.com/2025/09/22/robin-iris-radar/amp/) (2025-09-22) [A]. Bağımsız sonuç bulamadım.
- **HGH Spynel** (360° termal). İddia: modele göre insan algılama 2–8 km; drone menzili bulamadım. — [DirectIndustry](https://pdf.directindustry.com/pdf/hgh-systemes-infrarouges/spynel-series/7666-944265.html) (t.y.) [A]
- **Squarehead Discovair** (pasif akustik, 105°). İkincil rehber: S1000 180 m, Mavic Pro 120 m, Spark 90 m — [drone-warfare](https://drone-warfare.com/counter-uas/acoustic-detection/) (t.y.) [A]. Birincil test bulamadım.
- **OpenWorks SkyAI** (optik sınıflandırma/takip). İddia: Axis Q6215 kamerayla küçük drone 1 km üstü — [Unmanned Airspace](https://www.unmannedairspace.info/counter-uas-systems-and-policies/openworks-adds-low-cost-camera-technology-to-its-skyai-drone-detection-as-part-of-the-guardion-c-uas-system/) (t.y.) [A]
- **Sentrycs** (RF protokol analizi). Yönetici beyanı: 10 km ve üstü algılama — [DroneLife](https://dronelife.com/2026/04/22/sentrycs-counter-uas-world-cup-contracts/) (2026-04-22) [A]. RF yaymayan hedefi görememesi beklenir (çıkarım).
- **Echodyne EchoGuard** (radar, 120°×80°). Raporda üretici menzil grafiği var; sayıyı metinden çıkaramadım. — [ASSURE raporu](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K]
- **I-SEE** (Ukrayna; mevcut kameralarda görüntü işleme). Şirket: 5x zoom ile ~1 km, Mavic 3T termal ile 2,5 km'ye kadar — [United24](https://united24media.com/latest-news/ukraines-i-see-system-turns-invisible-tracking-russian-drones-in-real-time-without-emetting-radio-signals-16392) (t.y.) [A]
- **Pai Defence** (pasif RF ağı; optik değil), cephede kullanımda olduğu bildiriliyor — [Militarnyi](https://militarnyi.com/en/news/ukrainian-british-startup-pai-defence-raises-5-million-to-expand-drone-detection-network-along-the-front-line/) (t.y.) [A]
- **Sunflower Labs**: güvenlik drone'u; ~600 m uçuş yarıçapı algılama menzili değildir — [özellikler](https://sunflower-labs.com/specs) (t.y.) [A]

**Referans optik test (ürün değil)**
- Sandia, Ağustos 2016 testi: ticari VIS/SWIR/MWIR/LWIR kameralar, 3 drone tipi. LWIR en iyi kontrast, sonra VIS; SWIR zayıf. Kuş ve böcekler tüm bantlarda yanlış alarm kaynağı. LWIR'de ufkun bazı açılarında drone kontrastı kayboluyor. Analiz kestirimi (ölçüm değil): 0,5 m drone için yarım küre kapsamada 1 gigapiksel ile ~1750 m algılama, ~750 m değerlendirme. — [SAND2017-0921](https://www.osti.gov/servlets/purl/1342469) (Ocak 2017) [K]

### Inferences
- "Menzil" sözcüğü algılama, sınıflandırma, enstrümante menzil ve etki çapı için karışık kullanılıyor; ürünler doğrudan kıyaslanamaz.

### Gaps
- "SkyWatch" tipi ürün hakkında doğrulanabilir bilgi bulamadım.
- Walaris, Dedrone, Robin, HGH, Squarehead, OpenWorks, Sentrycs için bağımsız menzil testi bulamadım.

## Soru 2 — Hâlâ açıkça şikayet edilen sorunlar

### Takeaway
En iyi belgelenenler: kuş/gürültü kaynaklı yanlış alarm, görüş/bulut bağımlılığı, RF-sessiz hedefler. Kalibrasyon ve pasif mesafe için açık operatör şikayeti bulamadım.

### Cited Findings
- **Yanlış alarm ve kuş:** İnceleme makalesi, radar ekranlarında sıkça %50'den fazla sahte hedef bildirildiğini ve bunun operatör güvenini aşındırdığını aktarıyor; kuş–drone benzerliği ana neden. — [MDPI Drones 10/1/22](https://www.mdpi.com/2504-446X/10/1/22) (2025-12-31) [K]. İkincil aktarımdır.
- **CWA 18150 (COURAGEOUS):** algılama/takip/kimliklendirme sistemleri için test yöntemi; kuşlardan yanlış alarma bağışıklık ve kuş–drone ayrım testi istiyor; ayar eşiğinin yanlış alarmla dengelenmesini zorluk sayıyor. — [CWA 18150:2024](https://www.cencenelec.eu/media/CEN-CENELEC/CWAs/ICT/cwa-18150.pdf) (Ekim 2024) [K]. Ürün skoru yayımladığını görmedim.
- **GAO:** küçük uçan nesneler (kuş) ve elektromanyetik girişim yanlış algılama üretebilir — [GAO-22-105705](https://www.gao.gov/assets/gao-22-105705.pdf) (2022) [A]. GAO'nun havalimanı raporunda öne çıkan şikayet yetki belirsizliği — [GAO-24-107195](https://www.gao.gov/assets/d24107195.pdf) (2024) [A].
- **Hava/bulut:** Casia G'de alçak tavan performansı belirgin düşürdü (yukarıda, ASSURE). Kameralar kötü hava ve ışıktan etkileniyor; birçok çalışma hava koşulunu yeterince raporlamıyor — [MDPI Drones](https://www.mdpi.com/2504-446X/10/1/22) [K].
- **Pasif mesafe:** akustikte tek düğüm yalnız yön veriyor — [ASSURE](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K].
- **Maliyet:** inceleme makalesi sistem maliyet rakamı vermiyor — [MDPI Drones](https://www.mdpi.com/2504-446X/10/1/22) [K].
- **Birlikte çalışabilirlik:** NATO TIE26 (Mayıs 2026) sunumu "standarda uyum, birlikte çalışabilirlik demek değil" diyor — [NCIA sunumu](https://www.smgconferences.com/documentPortal/speakerPres/138371.pdf) (2026) [A].
- **ADS-B doğruluk verisinin tuzağı:** ADS-B tabanlı referans sistem performansını olduğundan iyi gösterebilir (işbirlikçi uçaklar kolay hedef) — [MDPI Drones](https://www.mdpi.com/2504-446X/10/1/22) [K].

### Inferences
- Yanlış alarm ve görünürlük, hizalamadan çok daha görünür bir dert.

### Gaps
- CISA kaynağı, doğrudan operatör anketi, FAA havalimanı testlerinden güncel sayısal yanlış alarm sonucu ve NATO TIE yanlış alarm/hizalama rakamı bulamadım.
- Maliyet için güvenilir birincil veri bulamadım.

## Soru 3 — EO/radar hizalama nasıl yapılıyor; ADS-B kullanan var mı?

### Takeaway
Akademide hedefsiz yörünge eşleme, köşe yansıtıcı ve ADS-B referanslı yöntemler var. Drone algılama satıcısının ADS-B ile hizalama yaptığını gösteren belge bulamadım.

### Cited Findings
- Genel sıra: önce radarın kendi boresight kalibrasyonu, sonra kamera–radar dış kalibrasyonu, sonra doğrulama; dış kalibrasyon radar iç hatasını örtmek için kullanılmamalı — [DEV rehberi](https://dev.to/richard_minsoogo/calibration-engineering-ch08-radar-calibration-en-1k8k) (t.y.; blog, zayıf) [A]
- Köşe yansıtıcıyla çok noktalı SVD ve hedefsiz otomatik dönme kalibrasyonu yöntemleri mevcut — [arXiv 1904.08743](https://arxiv.org/pdf/1904.08743) (2019) [A]
- Hareketli hedefin (drone) radar ve kamera yörüngelerini eşleyen hedefsiz yöntem: 18 cm altı RMSE, hareket yakalama referanslı, kısa mesafe deneyi — [PMC12737237](https://pmc.ncbi.nlm.nih.gov/articles/PMC12737237/) (t.y.) [A]
- ADS-B ile radar sistematik hata kestirimi 2015'te yayımlanmış — [HKXB](https://hkxb.buaa.edu.cn/EN/10.7527/S1000-6893.2015.0179) (2015) [A]; meteor radarında faz/mesafe/anten kalibrasyonu — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0273117725004636) (2025) [A]
- ADS-B ile termal (MWIR) kamera doğrulaması: 4 sorti, sivil yolcu uçakları, 3–7 km. Artık hata azimutta ortalama −0,04°, std 0,58°; yükselişte −0,03°, std 0,40°. ADS-B referansının kendi belirsizliği 0,08–1,77°. ADS-B 1 Hz, kamera 15 Hz (interpolasyon hatası). Drone/C-UAS'tan söz etmiyor. — [MDPI Sensors 26/22/7220](https://www.mdpi.com/1424-8220/26/22/7220) (2026-11-16) [K]
- CWA 18150'nin radar test maddelerinde "kalibrasyon bir kez mi, her açılışta mı gerekli, ne kadar sürüyor" kontrolü var; metinde "boresight" sözcüğünü bulmadım — [CWA 18150](https://www.cencenelec.eu/media/CEN-CENELEC/CWAs/ICT/cwa-18150.pdf) [K]
- Sahada ADS-B kullanımı: Sparrowhawk ADS-B izini radar iziyle birleştiriyor; ASSURE test kartında ADS-B algılama zamanı kaydediliyor. Bunlar füzyon/test kaydı, hizalama değil. ASSURE, EchoFlight (havadaki radar) için "calibration-free" ifadesini kullanıyor. — [ASSURE](https://assureuas.com/wp-content/uploads/2026/01/Task-5-Detect-and-Avoid-DAA-Flight-Testing-Final-Report.pdf) [K]
- Çok sensörlü akademik drone sistemi, bilinen uçakları ayırmak için ADS-B anteni kullanıyor — [arXiv 2007.07396](https://arxiv.org/pdf/2007.07396) (2020) [A]

### Inferences
- "ADS-B ile kalibrasyon" yeni fikir değil; olası boşluk, bunun kurulu C-UAS sahasında sürekli izleme aracı olarak paketlenmesi. Boşluğun gerçek olduğu kanıtlanmadı.
- MWIR çalışmasındaki 0,4–0,6° dağılım, dar görüş alanlı kameralar için kaba kalabilir; çok örnekle sabit sapma daha iyi kestirilebilir ama bunu ölçmek gerekir.

### Gaps
- Echodyne, Teledyne, Dedrone, Robin vb. kurulum/kalibrasyon kılavuzlarına erişemedim; satıcıların sahada nasıl hizaladığını bulamadım. "Kullanmıyorlar" denemez.

## Soru 4 — Mühendis neden ADS-B tabanlı öz-kalibrasyon/izleme aracı kullansın?

### Takeaway
**Tek cümle:** ADS-B yayınlayan uçaklar, kurulu kameranın/radarın yön sapmasını ve zaman içindeki bozulmasını hedef uçurmadan kontrol etmeye yarayan hazır bir referans olabilir; ancak C-UAS operatörlerinin bunu istediğine dair kanıt bulamadım ve sonuç küçük drone performansını temsil etmez.

### Cited Findings
- Destek: ek test odası gerekmeden açısal doğrulama gösterildi (yolcu uçaklarıyla) — [MDPI Sensors](https://www.mdpi.com/1424-8220/26/22/7220) (2026-11-16) [K]
- Destek: radar için ADS-B referanslı hata kestirimi literatürde var — [HKXB](https://hkxb.buaa.edu.cn/EN/10.7527/S1000-6893.2015.0179) (2015) [A]
- Karşı: yalnız ADS-B Out'lu uçaklar; doğruluk uçağın GNSS'ine ve NACp değerine bağlı; yakında referans belirsizliği büyük — [MDPI Sensors](https://www.mdpi.com/1424-8220/26/22/7220) [K]
- Karşı: ADS-B referansı performansı şişirebilir — [MDPI Drones](https://www.mdpi.com/2504-446X/10/1/22) (2025-12-31) [K]

### Inferences
- Dürüst konumlandırma: "drone algılama başarımı ölçer" değil, "sensörün yönü/saati/sağlığı kaydı mı?" uyarısı.
- ADS-B trafiği az olan sahada aracın değeri düşer; hedef sahada trafik sayımı ilk adım olmalı.
- Ürün fikri, en az birkaç operatör/entegratör görüşmesiyle sınanmalı.

### Gaps
- Aracın arıza süresini, maliyeti veya yanlış alarmı azalttığını gösteren kanıt bulamadım.
