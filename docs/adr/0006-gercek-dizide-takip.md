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
