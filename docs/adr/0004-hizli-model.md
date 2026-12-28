# ADR 4: Hızlı model ve seçim kuralı

Tarih: 2026-12-28. Dar modelin tespit başarısı ve boş makinedeki süreler **görülmeden** yazıldı.

## Sorun
C-b ölçütü (tam kare, 4 çekirdek, p95 ≤ 250 ms) 16 kanallı modelle büyük olasılıkla tutmaz: 31x31 ortalama ayrık hesaplanıp
süre 4,5 saniyeden 1,1 saniyeye indirildikten sonra bile makine doluyken 4 kat uzakta. İki yol var: kareyi küçültmek ya da
ağı daraltmak. Hedef birkaç piksel olduğu için küçültmek cismi siler.

## Karar
- Aynı ağ 8 kanalla eğitilir (evrişim işlemi yaklaşık dörtte bir), 3 tohum, aynı veri ve adım sayısı.
- Dar model, doğrulama setinde görüntü başına 0,1 yanlış alarmda recall'u **5 puandan az** düşürürse kullanılacak model o
  olur. Düşürürse tam model kalır ve C-b "tutmadı" yazılır.
- İki modelin süresi de raporlanır. Etiket hatası deneyinin ana sonucu 16 kanallı modelledir ve değişmez.
- Test seti iki model için de aynı tek koşuda kullanılır.

## Sonuç (2026-12-28)
Doğrulamada kayıp 1,15 puan, kural sağlandı: kullanılan model 8 kanallı. Testte kayıp 1,43 puan (%95 aralık -2,0 ile 6,0).
Yük %20'nin altındayken p95: hızlı model 228 ms (geçti), tam model 525 ms (tutmadı). Arada yerel ortalama ONNX dosyasından
C++ ön işlemesine taşındı; iki süre de bu halle ölçüldü. Makine doluyken hızlı modelin p95'i 773 ms idi.
