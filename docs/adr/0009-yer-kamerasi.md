# ADR 9: Dedektör yer kamerasında

Tarih: 2026-12-29. Svanström görüntülerinde hiçbir tespit sonucu görülmeden yazıldı.

## Soru
Havadan gri görüntüyle eğitilen dedektör, yerden çekilmiş görüntüde çalışıyor mu? Kısa bir ek eğitim ne kazandırır?

## Yöntem
- Svanström görünür videoları, griye çevrilir. Komşu numaralı klipler aynı uçuştan olabilir; bu yüzden bölme tek tek değil,
  sınıf içinde ardışık numara **bloklarıyla** yapılır: ilk %50 ek eğitim, sonraki %15 doğrulama, son %35 test.
- Isabet: tespit, kutu merkezine max(8 px, köşegenin yarısı) kadar yakın. Kare başına 0,1 yanlış alarm.
- Kuş ne hedef ne yanlış alarm sayılır; kuşa verilen tespit oranı ayrıca yazılır.

## Ölçüt (test, bir kez)
- **Y-a:** ek eğitimsiz hızlı model, uçak ve helikopterde top-hat'tan en az 10 puan iyi.
- **Y-b:** ek eğitim, uçak ve helikopterde ek eğitimsiz modele en az 10 puan katar.
- Drone sonucu ayrı yazılır, ölçüt konmaz. Genel "drone tespit ediyor" iddiası için yetmez: tek veri seti, yakın mesafe.
