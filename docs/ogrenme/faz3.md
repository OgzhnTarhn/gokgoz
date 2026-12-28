# Faz 3: Kalibrasyon ve sağlık izleme

## Matematik, sade hâliyle
1. **Yer.** Uçağın enlem, boylam ve yüksekliği, kameradan bakınca doğu-kuzey-yukarı (ENU) metreye çevrilir. Bu bir
   yön verir. Hava ışığı büker; ufka yakın yönlere kırılma düzeltmesi eklenir.
2. **Kamera.** Yön, dönme matrisiyle kamera eksenine geçer, odak uzunluğuyla piksele düşer, mercek bozulması eklenir.
   Bilinmeyenler: 3 açı, odak, merkez (2), bozulma ve saat farkı.
3. **En küçük kareler.** Beklenen piksel ile görülen piksel arasındaki farkı en aza indiren değerler aranır
   (Levenberg-Marquardt: büyük adım işe yaramazsa küçült).
4. **Uçuş hatası.** Bir uçağın 1000 karesi 1000 bağımsız ölçüm değildir. Konumu 60 m yanlışsa hepsi aynı yöne yanlıştır.
   Bu yüzden her uçuşa kendi gizli hatası eklenir ve denklemden elenir (Schur tümleyeni). Bunu yapmayan sistem kendine
   haksız yere güvenir.
5. **Eşleştirme.** Hangi iz hangi uçak bilinmez. Her (iz, uçak) çifti bir kamera yönü önerir, diğer izler oy verir.
   İki uçak benzer iyilikteyse eşleşme yapılmaz.

## Kamera kaydı mı?
Kamera dönünce bütün uçaklar aynı kurala göre kayar. Son 3-12 uçuşa ortak küçük bir dönme oturtulur. Dönme, kendi
belirsizliğine göre büyükse alarm verilir. Tek uçağın büyük sapması alarm değildir: GPS'i karıştırılmış olabilir.

## Dürüst taraf
- İlk ölçümde bildirilen belirsizlik fazla iyimserdi: %95 dediği bölge gerçeği %87,8-89,5 oranında kapsadı. Hata kalın
  kuyrukluydu. 1,5 katsayısı eklendi ve hiç görülmemiş bir günde sınandı. Bu fiziksel bir model değil, ayardır (ADR 3).
- Kamera benzetimdir, uçak yolları gerçektir. Gerçek kamerada mercek, sis ve titreşim ek hata getirir.

## Mülakat soruları
1. Saat farkı ile yön hatasını nasıl ayırıyorsun? *Farklı yönlere uçan uçaklarla. Saat farkı uçuş yönünde, dönme herkeste aynı yönde kaydırır.*
2. Neden RANSAC kütüphanesi değil? *Fikir aynı: çift öneri üretir, izler oy verir. Zaman farkı ve uçuş bazlı oy gerektiği için kendim yazdım.*
3. Kovaryansı 1,5 ile çarpmak hile değil mi? *Sınandığı günü görmeden seçildi ve öyle raporlandı. Kökteki çözüm kalın kuyruklu gürültü modelidir.*
4. Uçakların hepsi aynı yoldan geçerse? *Bazı parametreler ayırt edilemez, belirsizlik büyür. Güneybatıya bakınca hata kuzeyin yaklaşık 4 katı çıktı.*
5. GPS karıştırılırsa? *Uçuşların %10'u sahte konumluyken ölçtüm: medyan 0,32 mrad. Oran çok daha yüksek olursa oylama çöker, onu ölçmedim.*
