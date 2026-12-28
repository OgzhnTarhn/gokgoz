# Kapsam kararı

## Boşluk tablosu

| Boşluk | Kanıt | Yapabilir miyiz | Değeri | Beceri |
|---|---|---|---|---|
| Etiket hatası (piksel) dedektörü ne kadar bozar? | A raporu: ölçen çalışma bulunamadı | Evet, AOT ile gerçek görüntüde | Yüksek | Küçük hedef, deney tasarımı |
| Kaç uçakla, kaç saatte güvenilir kalibrasyon? | A raporu: süre eğrisi bulunamadı | Evet, gerçek Ankara yörüngeleriyle | Yüksek | Geometri, dayanıklı kestirim |
| Kamera kayınca ne kadar sürede fark edilir, kaç yanlış alarm? | Galileo eşik önermiş, sınamamış | Evet, kayma enjekte ederek | Yüksek | Tutarlılık sınaması |
| Kestirilen belirsizlik dürüst mü? | Galileo hata çubukları yanlılığı içermiyor | Evet, kapsama testi | Yüksek | EKF, NEES |
| GNSS karışması altında kalibrasyon | EASA: Ankara 1. sırada; çalışma bulunamadı | Evet, sahte konum enjekte ederek | Yüksek | Aykırı değer |
| Tek kameradan mesafe | Fiziksel olarak gözlenemez | Hayır | - | - |

## Ağırlıklar (puanlamadan önce yazıldı)

Özgünlük %25, yapılabilirlik %25, sektöre değeri %20, eksikleri kapatması %20, süre %10.

## Öneriler

**K1. Başlangıç fikri: evde kamera, kendini eğiten sistem.** Katkı: ucuz görünür kamerayla uçtan uca tekrar. Süre 3-5 ay,
maliyet kamera ve alıcı. En büyük risk hava ve saha verisi. Vazgeçme: 3 saatte 5 eşleşme yoksa.

**K2. Kalibrasyon güven zinciri.** Katkı: *trafik → kalibrasyon hatası → etiket hatası → dedektör kaybı* zincirini tek
sistemde ölçmek; sistem kalibrasyonunun bozulduğunu kendisi söyler. Gerçek yörünge ve gerçek görüntüyle, donanımsız
başlar; saha kaydı sonradan aynı hatta girer. En büyük risk benzetim ile saha farkı. Vazgeçme: belirsizlik kapsaması
düzeltilemiyorsa "kendini bilen" iddiası düşer.

**K3. ADS-B'siz: AOT üzerinde çok kareli küçük hedef dedektörü ve C++ motoru.** Belirgin biçimde farklı. Risk: kalabalık
alan, özgünlük düşük, kalibrasyon becerisi yok. Vazgeçme: yayımlanmış tabanı geçemezse.

| Ölçüt (ağırlık) | K1 | K2 | K3 |
|---|---|---|---|
| Özgünlük (25) | 2 | 4 | 1 |
| Yapılabilirlik (25) | 2 | 4 | 4 |
| Sektöre değeri (20) | 4 | 4 | 4 |
| Eksikleri kapatması (20) | 5 | 4 | 2 |
| Süre (10) | 1 | 4 | 4 |
| **Toplam (5 üzerinden)** | **2,9** | **4,0** | **2,85** |

**Seçim: K2.** Puanlar tek kişinin yargısıdır.

## Çıkarılanlar

- Tek kameradan mesafe: gözlenemez.
- Colab A100: model küçük, yerel RTX 4060 yetiyor.
- Drone iddiası: ölçülmeden söylenmez.
- Dört ekranlı arayüz: katkıyı kanıtlamıyor, tek ekrana indi.
- Çok kareli model: AOT kamerası hareketli, sabit kameraya aktarılacak sonuç vermez.

## Eklenenler

- GNSS karışmasına dayanıklılık.
- Kalibrasyon sağlık izleyicisi ve ölçülmüş yanlış alarm oranı.
- Saat farkının kestirilen parametre olması.
- Etiket hatası deneyi: kayma, gecikme ve eksik etiket ayrı ayrı.

## Yeni fazlar

2 kayıt ve yeniden oynatma, 3 kalibrasyon ve sağlık izleme, 4 etiket hatası deneyi, 5 açısal takip, 6 C++ motoru,
7 tek ekranlı arayüz, 8 paketleme. Saha kaydı bu fazların ardından kullanıcının yapacağı adımdır.
