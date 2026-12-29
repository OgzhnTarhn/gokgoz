# ADR 8: Durağan manzaradan kamera kayması

Tarih: 2026-12-29. Test kameralarına bakılmadan önce yazıldı.

## Sorun
Uçaklarla sağlık izleme 0,5° kaymayı 3 uçakta buluyor, 0,1° kaymayı bir günde denemelerin yalnız yarısında. 0,1° bizim kamerada
yaklaşık 5 pikseldir; görüntü hizalama için büyük bir fark.

## Karar
Kadrajın kullanıcının seçtiği durağan parçası (ufuk, çatı çizgisi, balkon demiri) referans görüntülerle hizalanır. Pencere ve sokak
bu parçaya alınmaz. Görüntü saklanmaz, yalnız kenar bilgisi tutulur. Uçaklarla izleme kalır: manzara kaymayı söyler,
uçaklar mutlak yönü doğrular.

## Veri
SkyFinder: 40-150 MB arası kameralar kimlik özetine göre sıralanır; ilk 4'ü ayar, sonraki 10'u test. Kareler gerçek, kayma
yapay. Kameranın gerçekten oynadığı anlar da yanlış alarm sayılır.

## Ölçüt (test, bir kez)
- **M-a:** geçerli karelerde eklenen kaymayı ölçme hatası medyan ≤ 0,5 piksel.
- **M-b:** 5 piksellik kayma, kamera başına denemelerin en az %95'inde ilk 5 geçerli karede bulunur.
- **M-c:** yanlış alarm, kamera başına 30 günde ≤ 1.
- Geçersiz sayılan kare oranı (gece, sis) ölçüt değil, ama raporlanır.
