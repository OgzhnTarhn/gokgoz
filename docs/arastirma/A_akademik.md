# A — Akademik ön çalışma: ADS-B'yi bedava gerçek veri olarak kullanmak

Erişim tarihi: 2026-12-28. **TAM** = tam metin okundu, **KISMİ** = yalnız ilgili bölümler, **ÖZET** = yalnız özet, arama sonucu ya da otomatik sayfa özeti (rakamları alıntılamadan önce kaynaktan doğrula).

## Beş ana makale

### Takeaway
ADS-B ile dış kalibrasyon, otomatik etiketli değerlendirme ve haftalık kamera yönü izleme daha önce yapılmış. Bu beş makalenin hiçbiri ADS-B etiketiyle dedektör eğitip etiket gürültüsünün etkisini ölçmüyor.

### Cited Findings

**1) Dominé ve ark., Galileo devreye alma** — [arXiv 2411.07956](https://arxiv.org/abs/2411.07956), v2 2025-02-08, Sensors 2025-01-28. TAM.
- Veri: tek site (Massachusetts), 8 adet LWIR Boson 640, 10 fps, beş ay (Ocak–Mayıs 2024). ADS-B, OpenSky'dan; kendi alıcıları sürekli çalışmamış.
- Yöntem: satranç tahtasıyla iç kalibrasyon; uçaklarla PnP dış kalibrasyon; YOLOv5 (yalnız sentetik veriyle eğitilen seçilmiş) + SORT.
- Yön izleme (§2.2.4): her hafta, en az 20 uçakla yeniden çözüm; eşleşme eşiği 20 px, ±5 s, 2 km; Euler açıları ~%1 oynuyor; herhangi bir açı >1° değişirse alarm verilebileceği öneriliyor. Hata çubukları kutu merkezi belirsizliğini içermiyor.
- Sonuçlar: elle etiketli 314 videoda sentetik model precision %73,7, recall %62,7 (IoU 0,01); karışık model recall %6,6 (karışık verinin gerçek etiketleri sentetik modelin yüksek güvenli tespitleri). ADS-B değerlendirmesi: 10 km karede 27.467 uçak, 3.678 tespit; kabul %41, kare verimi %36, toplam %13,4.
- 502.015 iz: **tüm nesneler** (yaprak, bulut, kuş dahil; 7 yan kamera); uçaklar ~%0,7. Sentetik videoda bir gerçek iz ortalama ~3 parçaya bölünüyor.
- Sınırlar: zaman damgaları zayıf, mesafe yok, verim havaya, menzile, boyuta bağlı.
- Yapmadıkları: ADS-B etiketiyle eğitim; dekalibrasyon alarmının doğrulanması.
- Gelecek iş: çoklu sensör, triangülasyon, 16-bit kayıt, gerçek veriyi artırma.
- Veri "istek üzerine"; kod beyanı bulamadım.

**2) Loeb ve ark., üç siteli triangülasyon** — [arXiv 2610.06922](https://arxiv.org/html/2610.06922v1), 2026-10-02 (Sensors'a gönderilmiş). TAM.
- Veri: Las Vegas, 3 site (taban 2 ve 10 km), 21 LWIR kamera, **bir hafta** (24–30 Mayıs 2026), 1.650 kamera-saat, 213,6 M tespit, 5.313.389 iz. 44.417 iz tanımlanmış (41.337 uçak).
- Yöntem: YOLO11 izleme; ADS-B ile yinelemeli dış kalibrasyon (Wahba; 2.645 uçak izi, 22–23 Mayıs; >5 km); ağırlıklı ışın kesiştirme; kovaryans M⁻¹ (yazarlar: kalibrasyon yanlılığını içermediği için alt sınır).
- Hata: ADS-B telafisiz gecikmesi −0,2…+0,4 s; yeniden izdüşüm medyanı 4,07 px (90. yüzdelik 13,66); 21 kameranın 11'i 5 px altında; açısal belirsizlik ~4,7 mrad.
- Sonuç: 3 sitede 588/593 uçak ±%5 mesafe (%66 ±%1); tek site çiftinde %83,2; hız ±%5: %78 ve %63.
- İç tutarsızlık: Şekil 12–13 üç site için n=739, ±%5 mesafe %100 ve hız %88 diyor; metin n=593, %99 ve %78.
- Sınırlar: bir hafta, az bulut; gürültülü nokta kestirimi; rüzgârla kamera kayması olabilir ama ölçmek için veri yetmiyor.
- Yapmadıkları: eğitim, dekalibrasyon algılama, kalibrasyon süresi analizi, tek kameradan mesafe.
- Gelecek iş: gerçek zamanlı Bayes filtresi, olasılıksal veri ilişkilendirme, görünür kameralar.
- Veri istek üzerine; kod bulamadım.

**3) Svanström ve ark., sensör füzyonlu drone tespiti** — [arXiv 2207.01927](https://arxiv.org/abs/2207.01927), v2 2022-10. KISMİ + otomatik sayfa özeti.
- Veri: termal (320×256), görünür, ses; 650 video, ~203 bin etiketli görüntü; İsveç havaalanları; drone en çok 200 m.
- Yöntem: balıkgözü + pan/tilt; YOLOv2; ses LSTM; ADS-B **ayrı bir sensör** olarak (kategori yoksa "uçak", güven 0,75).
- Metrik: F1 termal 0,760, görünür 0,785, ses 0,932; füzyon %78, en iyi tek sensör %67 fırsat yakalamış.
- Sınırlar: yalnız gündüz, balıkgözü drone için ~50 m, FPS düşmesi.
- Gelecek iş: ADS-B'yi gerçek veri sayıp görüntü kaydetmek ve dedektörü düzenli yeniden eğitmek (çevrimiçi öğrenme). **Fikir 2022'de yazılmış.**
- Veri açık: [Zenodo 10.5281/zenodo.5500576](https://doi.org/10.5281/zenodo.5500576); kod beyanı bulamadım.

**4) Son ve ark., kare düzeyi etiket** — [arXiv 2610.07705](https://arxiv.org/abs/2610.07705), v1 2026-10-06, v2 2026-11-23. TAM (yöntem, sonuçlar, sınırlar; ekler hariç).
- Veri: CST Anti-UAV, Anti-UAV410 (termal), ek olarak AOT (görünür gri).
- Yöntem: yalnız var/yok etiketiyle ResNet-18 + 1×1 okuma katmanı; tek kare; nokta tespiti.
- Metrik (CST): hit16 0,566; Pd@FA0,5 0,482. Aynı tabloda YOLO26s 0,715 ve 0,693. Kare farkı hit16 0,551 ama Pd@FA0,5 0,006. Düşük sinyal/karmaşa çeyreklerinde hit16 ~0,30.
- Aynı etiket sayısı çok videoya yayılırsa belirgin biçimde iyi (hit16 0,531'e karşı 0,236–0,320).
- Sınırlar: veri setleri arası aktarım kötü (0,641→0,209); eşik kalibrasyonu yeni sahnede tutmuyor (%5 hedef, %33 gerçekleşen).
- Yapmadıkları: çok kare, izleme, ADS-B, kaymış kutu/zaman gürültüsü deneyi.
- Gelecek iş: başka sensör/omurga, gerçek etiketleme süresi, kalibrasyon. Kod bağlantısı bulamadım.

**5) Ghosh ve ark., AirTrack** — [arXiv 2209.12849](https://arxiv.org/abs/2209.12849), v3 2023-03-20. TAM.
- Veri: Amazon AOT (~164 saat, 3,3 M+ etiketli kare, 2448×2048, gri); Cessna ve helikopterle uçuş testleri, elle etiketli.
- Yöntem: kare hizalama, iki aşamalı HRNet, ofset izleme, ikinci sınıflandırıcı, 2B Kalman, görüntüden mesafe kestirimi.
- Metrik: precision 0,99, recall 0,46 (ufuk altı 0,36), FPPI 0,0018; iz olasılığı >%95 yalnız ~700 m'ye kadar; medyan mesafe hatası ≤%15, ~1,5 km'ye kadar.
- Sınır/gelecek iş: ufuk altı recall. Uçan kamera; ADS-B etiketi kullanmıyor. Kod beyanı bulamadım.

### Inferences
- Hiçbiri "tek sabit görünür kamera + ADS-B'den eğitim etiketi + etiket gürültüsü ölçümü" yapmıyor.
- Galileo'daki kovaryans yalnız rastgele hatayı taşıyor; kalibrasyon yanlılığını da söyleyen belirsizlik açık alan.

### Gaps
- Galileo kodu ve verisi açık değil gibi (yalnız beyana bakıldı).

## ADS-B etiketiyle dedektör eğiten kim; etiket gürültüsünü ölçen var mı?

### Takeaway
ADS-B ile otomatik etiketleme fikri birkaç yerde var. Gecikme/kalibrasyon hatasının eğitilen dedektöre etkisini sayıyla ölçen çalışma **bulamadım**.

### Cited Findings
- [TartanAviation](https://arxiv.org/html/2403.03372v1) (2024-03; Scientific Data sürümü de var), ÖZET: 3,1 M görüntü; ADS-B, AirTrack önerilerini 100 px eşiğiyle süzüyor, sonra kare kare insan düzeltiyor; dış kalibrasyon elle işaretlenen noktalarla PnP-RANSAC. Yeniden izdüşüm hatası ve etiket gürültüsü raporlanmamış. Veri ve betikler açık ([sayfa](https://theairlab.org/tartanaviation)).
- [AirLab proje sayfası](https://theairlab.org/aircraft-detection/) (2020-11-30), ÖZET: ADS-B'den otomatik gerçek etiket üretileceği yazılmış; araç o tarihte yapım aşamasında.
- [Boeing patenti US11798427](https://patents.google.com/patent/US11798427) (verilişi 2023-10-24), ÖZET (ilk 100 bin karakter): ADS-B konumunu görüntüye yansıtıp otomatik etiketliyor; **kutu boyutu konum belirsizliğine göre büyüyüp küçülüyor**; eğitim öncesi doğrulama adımı var. Ölçüm bulamadım.
- [IQT Labs SkyScan](https://github.com/IQTLabs/SkyScan) ve [denetim yazısı](https://www.iqt.org/library/iqt-labs-releases-audit-report-of-skyscan-an-automated-system-that-labels-images-of-aircraft) (2023), ÖZET: ADS-B ile PTZ kamerayı uçağa çevirip uçak tipi sınıflandırıcısı için otomatik etiketli veri topluyor; açık kaynak. Denetim bulgularını okumadım.
- [George ve ark.](https://arxiv.org/abs/2008.06352) (2020-08), ÖZET: telafisiz gecikme DO-260B bütçesi (−200…+400 ms) içinde; ortalama ±50 ms altında.
- Gürültülü kutu (ADS-B'siz): [DN-TOD](https://arxiv.org/abs/2401.08056) (2024-01), ÖZET: küçük nesne dedektörleri kutu hatasına çok duyarlı; %30 kutu gürültüsü mAP'i yaklaşık yarıya indiriyor; %40 karışık gürültüde yöntemleri tabana +4,9 puan ekliyor.
- [Noise-Robust Tiny Object Localization with Flows](https://arxiv.org/html/2601.00617) (2026-01), ÖZET: sıkı konum kaybı gürültülü kutulara aşırı uyabiliyor.
- Tek nokta etiketi: [LESPS](https://arxiv.org/html/2304.01484v3) (CVPR 2023), ÖZET: kızılötesi küçük hedefte nokta etiketiyle tam denetimin IoU'da %70+, tespit oranında %95+'ı. Kaydırılmış noktaya dayanıklılık ölçümünü aramada bulamadım.

### Inferences
- "ADS-B ile otomatik etiket" tek başına yenilik **değil**.
- Yeni olabilecek: (a) zaman kayması ve yönelim hatasını kontrollü enjekte edip küçük hedef dedektörünün bozulma eğrisini çıkarmak; (b) belirsizliği etikete/kayba taşıyan eğitimi sabit kutu ve elle etiketle karşılaştırmak. Boeing patenti belirsizlikle kutu büyütmeyi zaten anlatıyor; fark ölçümde olmalı.
- Gecikme iz boyunca sabit, uçaktan uçağa değişiyor (2610.06922); yani gürültü bağımsız değil, iz başına kayma olarak modellenmeli.

### Gaps
- Tez ve konferans literatürü sınırlı arandı; "bulamadım", "yok" demek değil.

## Trafik yoğunluğuna karşı kalibrasyon süresi; ADS-B ile dekalibrasyon algılama

### Takeaway
Süre–yoğunluk eğrisini çıkaran çalışma bulamadım. ADS-B ile kayma algılama ise **önerilmiş ve uygulanmış**, ama enjekte edilmiş kaymayla doğrulanmamış.

### Cited Findings
- En yakın iş [2411.07956 §2.2.4](https://arxiv.org/abs/2411.07956) (TAM): haftalık, ≥20 uçak, >1° alarm önerisi; büyük hata çubukları istatistik azlığıyla ilişkili.
- [2610.06922](https://arxiv.org/html/2610.06922v1) (TAM): iki günde 2.645 uçak izi (kamera başı medyan 82); yeniden kalibrasyon takvimi yok.
- [Szenher ve ark.](https://arxiv.org/abs/2305.18555) (2023, J. Astron. Instrum.), KISMİ: ADS-B + Wahba ile dış kalibrasyon; görüntü noktaları elle; kameranın zamanla kayabileceği ve sürekli doğrulama gerektiği yazılmış; haftalık planlanmış.
- [Huang ve ark., MWIR + ADS-B](https://www.mdpi.com/1424-8220/26/22/7220) (2026-11-16), KISMİ: dokuz sorti; LOS hatası azimut std 0,58°, yükseliş 0,40°; NACp 8–10 (10–92,6 m); takipli döner platform, az veri.
- Yıldızla: [Global Meteor Network](https://arxiv.org/pdf/2107.12335) (2021), ÖZET: termal genleşmeyle yön kayıyor; her tespit karesinde otomatik yeniden kalibrasyon. [González Fernández ve ark.](https://arxiv.org/abs/2609.15724) (2026-09), ÖZET: tek kareden yıldız kalibrasyonu, medyan 0,70 px; `ascal` paketi açık.
- [StOCaMo](https://d-nb.info/1340298791/34) ailesi (Pattern Analysis and Applications 2024 uzantısı), ÖZET: stereo için çevrimiçi dekalibrasyon algılama (EuRoC/KITTI'de %96,2); ADS-B'siz.
- [PTZ-Calib](https://arxiv.org/abs/2502.09075) (2025-02), ÖZET: genel PTZ kalibrasyonu; ADS-B yok.

### Inferences
- Seyrek trafikte en savunulabilir katkı: "σ hedefine ulaşmak için kaç uçak / kaç gün" eğrisi, gökyüzü kapsaması (uçuş koridoru dejenerasyonu) ve dekalibrasyon algılama gecikmesi / yanlış alarm oranı (enjekte kaymayla).
- Galileo yoğunluğu Ankara'da varsayılamaz. Gündüz görünür kamerada yıldız yok; gece yıldızlar bağımsız doğrulama olarak kullanılabilir.

### Gaps
- Ankara trafik yoğunluğu bu görevde araştırılmadı.

## Öncül iddiaları doğru mu?

### Takeaway
Üç rakamın da kaynağı var, ama üçü de bağlamından koparılırsa yanlış.

### Cited Findings
- **"5 ay, ~500.000 iz"**: [2411.07956](https://arxiv.org/abs/2411.07956)'ya ait; Ekim 2026 makalesine değil. Uçak izi değil, her tür nesnenin parçalı izleri; uçak ~%0,7; termal.
- **"Uçakların %99'u %5 mesafe hatası içinde"**: yalnız **üç siteden** triangüle edilen 593 uçak (kendisi 588/593); site çiftinde %83. Tek kamera sonucu değil. Uçaklar ADS-B eşleşmesiyle seçilmiş ([2610.06922](https://arxiv.org/html/2610.06922v1)).
- **"1,8 px kanat açıklığında %50 tanıma"**: metin "identification" diyor: kamera başına uçak geçişinin bir ize eşlenmesi (tespit+izleme+eşleme), sınıf **tanıma değil**. Eksen-eşdeğeri LWIR piksel, en yakın geçiş; ufka yakınlar çıkarılınca 1,5 px; kanat açıklığı uçakların %76'sında biliniyor (aynı kaynak).

### Inferences
- Görünür kameraya 1,8 px eşiği aktarılamaz: kontrast fiziği, dedektör ve optik farklı. Kendi eşiğini ölçmek küçük ama gerçek bir katkı olur.
- "ADS-B kusursuz gerçek veri" varsayımı yanlış: gecikme, NACp, ~1 Hz güncelleme, barometrik/geometrik irtifa, ADS-B'siz hedefler (drone, kuş) var. Özellikle drone/kuş etiketi ADS-B'den gelmez.

### Gaps
- Kullanıcının bu rakamları hangi metinden aldığını bilmiyorum.

## Komşu alanlar: küçük hedef, çok kare, drone-kuş, yalnız-kerteriz

### Takeaway
Dedektör ve filtre tarafı olgun; buradan yenilik beklemek zor, hazır yöntem alınmalı.

### Cited Findings
- [TDCNet](https://ojs.aaai.org/index.php/AAAI/article/view/37385/41347) (AAAI), ÖZET: hareketli kızılötesi küçük hedef; 15.106 görüntülük IRSTD-UAV.
- [Low-Level Matters](https://arxiv.org/html/2503.02220v1) (2025-03), ÖZET: çok kareli kızılötesi küçük hedef için verimli hibrit mimari.
- [Peng ve ark.](https://arxiv.org/abs/2505.04917) (2025-05), ÖZET: kare dinamiği + basit dedektör; 4. Anti-UAV yarışmasında 1. ve 2.
- [Laroca ve ark.](https://arxiv.org/abs/2504.19347) (v2 2025-11), ÖZET: YOLOv11, kopyala-yapıştır (kuş dahil), zamansal son işlem; Drone-vs-Bird 2025 birinciliği yazarların beyanı.
- [Aidala & Hammel](https://zenodo.org/record/1280583/files/article.pdf) (1983), ÖZET: değiştirilmiş kutupsal koordinatlarda EKF kararlı, gözlenebilir ve gözlenemez durumları ayırıyor; gözlemci manevrası olmadan mesafe gözlenemez. PDF'i açamadım.
- [MATLAB pasif mesafe örneği](https://www.mathworks.com/help/fusion/ug/passive-ranging-using-a-single-maneuvering-sensor.html), ÖZET: Kartezyen EKF mesafede sahte güvene kapılabiliyor.

### Inferences
- Sabit tek kamerada, manevrasız hedefin mesafesi yalnız açıdan gözlenemez; mesafe ancak ek bilgiyle (boyut, irtifa varsayımı, ADS-B) gelir. "Tek kameradan mesafe" vaadi yapılmamalı.
- **Hâlâ yeni görünenler (arama sınırı içinde):** (1) ADS-B etiket gürültüsünün eğitime etkisinin ölçümü; (2) yanlılığı da içeren, ADS-B ile doğrulanmış (kapsama testi) kalibrasyon belirsizliği; (3) seyrek trafikte kalibrasyon süresi eğrisi; (4) kayma algılamanın gecikme/yanlış alarm ölçümü; (5) ucuz görünür kamerada piksel boyutuna karşı tamamlılık. **Yeni olmayanlar:** ADS-B ile dış kalibrasyon, otomatik etiket/değerlendirme, ADS-B ile haftalık yön izleme, "ADS-B etiketiyle yeniden eğit" fikri.

### Gaps
- MPC-EKF için güncel karşılaştırma ve görünür bantta çok kareli küçük hedef çalışmaları derin aranmadı.
