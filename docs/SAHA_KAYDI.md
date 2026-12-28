# Saha kaydı talimatı (telefonla, yaklaşık 1 saat)

Bu adım yapılmadan hiçbir belgede "sahada çalışıyor" yazılmaz.

## Önce
1. Yön: **kuzey ya da kuzeydoğu**. Ankara ölçümünde güneye göre 4 kat fazla uçak geçiyor.
2. Yer: kadrajda pencere, sokak, komşu, askeri tesis olmasın. Yalnız gökyüzü. Lens güneşe dönmesin.
3. Hava: açık. Uzak ufuk net görünüyorsa uygundur.

## Çekim
1. Telefonu tripoda ya da sabit bir yere koy; çekim boyunca **hiç kıpırdamasın**.
2. Ana (1x) kamera, 4K, 30 fps. Odağı sonsuza kilitle, pozlamayı kilitle, sabitlemeyi (stabilizasyon) **kapat**.
   Sabitleme açıksa görüntü kayar ve kalibrasyon anlamını yitirir.
3. Alt kenar ufkun biraz üstünde, telefon yaklaşık 25-30° yukarı baksın. Pusuladan yönü (±10° yeter) not et.
4. İlk 10 saniyede saniyeyi gösteren internet saatini (ör. time.is) kadraja sok; saat farkı bununla başlatılır.
5. En az 30 dakika çek. Gördüğün uçakların saatini elle yaz.

## Kaydı çözmek
Videoyu ve notu `data/saha/` altına koy (git dışıdır), konumu `.env` dosyasına **sen** yaz.
Uçuş verisi ertesi gün adsb.lol günlük arşivinden `tools/trafik_indir.py` ile alınır.

## Kabul
Açık havada 3 saatte en az 5 uçak hem görünmeli hem eşleşmeli. Trafik ölçümü bu sayının rahat aşılacağını gösteriyor;
belirsiz olan kontrast ve pustur.

## Sonra değer katacak alışveriş (karar senin)
| Öncelik | Parça | Neden | Yaklaşık |
|---|---|---|---|
| 1 | RTL-SDR alıcı ve anten | Saniyelik ADS-B, kendi saatinle; API sınırı yok | 45-50 USD |
| 2 | Pi HQ kamera ve 6 mm lens | Sabit pozlama ve gerçek zaman damgası | 55 USD + lens |
| 3 | Jetson Orin Nano Super | Gömülü ölçüm | 399 USD |

Fiyatlar yurt dışı liste fiyatıdır, Türkiye fiyatı bulunamadı.
