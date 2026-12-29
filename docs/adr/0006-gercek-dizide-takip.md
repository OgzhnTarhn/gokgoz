# ADR 6: Gerçek dizide tespit ve takip birlikte

Tarih: 2026-12-29. Dizi verisi indirilmeden ve hiçbir takip sonucu görülmeden yazıldı.

## Soru
Takip, tek karede kaçan cismi sonraki karelerle kapatıyor mu? Şimdiye kadar takip yalnız benzetim tespitleriyle ölçüldü.

## Veri
AOT'tan 50 ardışık karelik (yaklaşık 5 sn) diziler: ayar için 16 doğrulama uçuşu, sonuç için 40 test uçuşu. Test uçuşlarından
daha önce yalnız ikişer kare kullanılmıştı ve model onlara göre seçilmedi. Uçuşlar tohumla, sonuca bakılmadan seçilir.

## Yöntem
- Dedektör: hızlı model (`modeller/gokgoz_w8.onnx`), değişmeden.
- AOT kamerası uçakta; cisim kareler arası medyan 7 piksel oynuyor. İzleyici sabit kamera varsaydığından ardışık kareler
  arka plan noktalarıyla hizalanır. Yer kamerasında bu adım gerekmez.
- İz puanı, son 10 karedeki tespit puanlarının ortalamasıdır; görülmeyen kare 0 sayılır.
- Eşikler ve izleyicinin gürültü ayarı yalnız doğrulama dizilerinde seçilir. Test bir kez koşulur.

## Ölçüt (8 px, kare başına 0,1 yanlış)
- **S-a:** takip çıktısının recall'u, aynı karelerde tek kare dedektöründen en az **5 puan** yüksek.
- **S-b:** en az 20 karede görünen hedeflerden izlenebilenlerin (karelerinin yarısında bulunan) en az **%80'i** tek kimlikle izlenir.

Tutmazsa öyle yazılır.

Not (sonuç görülmeden, 2026-12-29): 11 test ve 2 doğrulama uçuşunda aynı anı iki ayrı AOT parçası kaydetmiş. Bunlar ayrı dizi
olarak işlenir, istatistikte tek uçuş sayılır. Toplam 51 test ve 18 doğrulama dizisi.

## Yöntem değişikliği (2026-12-29, test dizilerine bakılmadan)
İlk doğrulama koşusunda takip tek kareden kötü çıktı: %48,0 ve %50,5. İki sebep bulundu, ikisi de yalnız doğrulamada:
- İz puanı hep 10'a bölündüğü için yeni iz haksız düşük puan alıyordu (ilk 5 karede recall %0, 15. kareden sonra %59).
  Artık puan, iz onaylandığından beri geçen kare sayısına bölünür (en çok 10).
- Seçilen ayar ızgaranın köşesindeydi; gürültü ayarı 1e-4'e, sigma 8 piksele kadar genişletildi.

Ölçütler **değişmedi** ve başlangıç kareleri hesaptan çıkarılmadı. Ek bilgi olarak, ölçüt sayılmadan, 15. kareden sonraki
recall da raporlanır; sürekli çalışan bir kamerada başlangıç payı küçüktür.

## Sonuç (test, 2026-12-29, bir kez koşuldu)
40 uçuş, 51 dizi, 2.550 kare. Tek kare **%55,9**, takiple **%63,7**: fark 7,8 puan [1,4-13,9]. S-a **geçti**, ama aralığın alt ucu
5 puanın altında; yani kazanç var, 5 puandan büyük olduğu kesin değil. İzlenebilen 32 hedefin 32'si tek kimlikle izlendi:
S-b **geçti**. Görünen 46 hedefin 14'ü karelerinin yarısında bile izlenemedi. Diziler 5 saniyeliktir, daha uzun süre ölçülmedi.
