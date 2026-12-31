# ADR 10: Kalibrasyonu dedektörün ölçülmüş başarısına bağlama

Tarih: 2026-12-31. Ölçümden **önce** yazıldı.

## Sorun
Kalibrasyon benzetimi, 4 pikseli aşan geçişlerin %80'inin iz bıraktığını ve saatte 4 sahte iz çıktığını varsayıyordu. İkisi de
ölçülmedi. Dedektör 8 pikselden küçük cisimlerin tek karede yalnız %15'ini buluyor.

## Karar
Benzetim artık saniyede bir kare için tespit üretir ve bunları saha hattının izleyicisinden (`pixtrack.build_tracks`) geçirir.
- Bulma oranı `etiket_test.json` dosyasındaki hızlı modelin boyut tablosundan okunur; elle sayı yazılmaz.
- Yanlış tespit oranı görüntü başına 0,1'dir ve 4K karenin alanına göre büyütülür (yaklaşık 0,17). Yerleri düzgün dağılır.
- 4 pikselden küçük cisim görülmez sayılır.
- Bir uçağın art arda karelerde birlikte mi görüldüğü bilinmiyor. İki uç ölçülür: her kare bağımsız, ve 30 saniyelik kümeler
  (küme içinde aynı şans). **Ölçüt ikisinde de tutmalı.**

## Ölçüt
Yeni tohumlar (70000'den başlar), koşul başına 60 deneme, 20 ve 23 Aralık trafiği, bir kez. İzleyici ayarı değiştirilmez.
Çözüm bulunamayan deneme sonsuz hatalı sayılır; eski ölçüm onları dışarıda bırakıyordu.
- **Z-a:** kuzey, 3 saat: hata medyanı ≤ 1,0, %90'lığı ≤ 2,5 mrad (K-a sınırları).
- **Z-b:** aynısı, uçuşların %10'u sahte konumlu: medyan ≤ 1,5 mrad.
- **Z-c:** bildirilen %95 bölgenin merkezde ve köşede kapsaması %90-99.
- **Z-d:** güvenilir denen bütün çözümlerin en çok %1'i 5 mrad'dan fazla yanlış.
- **Z-e:** 3 saatte güvenilir çözüm oranı, bütün denemelere göre: kuzey ≥ %95, güney yönleri ≥ %80.

Z-a tutmazsa 6 ve 10 saatlik kayıtların sonucu da yazılır: "kaç saat kayıt gerekir?" Tutsa da tutmasa da README'nin ana sayısı
bu ölçümden gelir, eskisi "iyimser varsayım" diye kalır.

## Sınırlar
- Bulma oranları havadan çekilmiş görüntüden gelir; yer kamerasında farklı olabilir. Kesin cevap saha kaydındadır.
- Gerçek yanlış alarmlar (bulut kenarı, direk) aynı yerde tekrarlar; düzgün dağılım bunu kapsamaz.
- Sağlık izleyicisi (K-d) bu turda yeniden ölçülmez; günlerce trafik işlediği için ayrı koşulacak.
