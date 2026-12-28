# E2: Ankara trafiği ölçümü

Veri: adsb.lol günlük arşivi (ODbL 1.0), 2026-12-23 Çarşamba, tam gün. Referans nokta şehir merkezi (39,93 K, 32,86 D),
gerçek kamera konumu değil. Betikler: `tools/trafik_indir.py`, `tools/trafik_analiz.py`.

Varsayılan kamera: 3840 piksel genişlik, 65° x 40° görüş alanı, alt kenar 10° yükseklikte.
**Bulut, pus, güneş ve kontrast hesaba katılmadı; bütün sayılar üst sınırdır.**

| Ölçüm | Değer |
|---|---|
| 150 km içindeki geçiş | 1168 |
| Gökyüzünün herhangi bir yerinde ≥ 4 piksel | 454 (08-18 arası 186) |
| En yakın mesafe, medyan | 16,7 km |
| En büyük piksel boyutu, medyan | 6,8 |
| Geometrik irtifası olan nokta | %98 |
| Arşivdeki nokta aralığı | medyan 14,7 sn, %90'ı 19,9 sn altında |

08-18 arası, tek kamera yönüne göre geçiş sayısı:

| Yön | K | KD | D | GD | G | GB | B | KB |
|---|---|---|---|---|---|---|---|---|
| ≥ 4 piksel | 118 | 107 | 97 | 70 | 27 | 28 | 47 | 109 |
| ≥ 8 piksel | 31 | 23 | 29 | 27 | 7 | 8 | 8 | 27 |

### Hafta sonu karşılaştırması

2026-12-20 Pazar, aynı ayarlar: 150 km içinde 1289 geçiş, ≥ 4 piksel 496. 08-18 arası yön başına ≥ 4 piksel:

| Yön | K | KD | D | GD | G | GB | B | KB |
|---|---|---|---|---|---|---|---|---|
| Pazar | 149 | 121 | 137 | 101 | 34 | 33 | 55 | 145 |

### Ara değerleme hatası

Arşivdeki her noktanın, komşularından kestirilen konuma uzaklığı (metre). Yer gerçeği hatasının kaba ölçüsüdür.

| | %50 | %90 | %99 |
|---|---|---|---|
| Yatay | 8,6 | 23,8 | 69,7 |
| Dikey | 1,8 | 8,8 | 44,8 |

Noktaların %1,1'i fiziksel olarak imkânsız sıçrama olduğu için atıldı.

## Sonuç

- Görev tanımındaki "trafik azlığı 1 numaralı risk" varsayımı **çürüdü**. O ölçüm tek anlıktı ve OpenSky'ın
  bölgedeki alıcı kapsamasına bağlıydı. "3 saatte 5 uçak" ölçütü açık havada kuzey yönünde bol payla aşılabilir.
- Yön seçimi 4 kat fark yaratıyor: kuzey ve kuzeydoğu iyi, güney kötü.
- Arşiv noktaları ~15 saniye arayla. Düz uçuşta ara değerleme yeterli, dönüşte hata büyür. Canlı kayıtta 1 saniyelik
  veri gerekir; bu yüzden kendi alıcısı (yaklaşık 40-50 USD) uzun vadede en değerli donanımdır.
- Hafta içi ve pazar birbirine yakın çıktı. Yalnız aralık ayından iki gün ölçüldü; mevsim farkı bilinmiyor.
