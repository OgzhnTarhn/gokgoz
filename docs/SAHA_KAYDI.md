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
Uçuş verisi ertesi gün adsb.lol günlük arşivinden `tools/trafik_indir.py` ile alınır. `GOKGOZ_LAT` ve `GOKGOZ_LON` ortam
değişkenleri tanımlıyken:

```powershell
uv run gokgoz isle data/saha/video.mp4 --baslangic 2026-12-30T10:00:05+03:00 --yon 10 --egim 28 --ucus data/adsb/2026-12-30.parquet
```

`--baslangic` ilk karenin saatidir (time.is görüntüsünden). Telefon kaydı böldüyse dosyalar sırayla yazılır. Rapor
"kalibrasyon güvenilir" demiyorsa sonuç kullanılmaz. Raporda konum yazmaz; ama yön, saat ve uçak kimliği birlikte konumu ele
verebilir, bu yüzden `data/saha/` dışına çıkarma. Bu komut gerçek telefon videosuyla henüz denenmedi.

Uçaklar videoda görünüyor ama izler az çıkıyorsa aynı komutu `--izleyici seyrek` ile de dene. Bu seçenek seyrek görülen küçük
uçaklar içindir, henüz ölçülmedi ([ADR 12](adr/0012-seyrek-izleyici.md)).

En az 4 uçak eşleşirse raporda `ayrilan_ucak` da çıkar: her uçak sırayla dışarıda bırakılır ve yönü kalanlarla tahmin edilir.
`hata_medyan_mrad`, `beklenen_medyan_mrad` ile aynı büyüklükteyse sistem hatasını doğru biliyor demektir
([ADR 11](adr/0011-ayrilan-ucakla-hata.md)).

İsteğe bağlı iki maske, videoyla aynı boyutta siyah beyaz PNG'dir:
- `--maske`: beyaz yerler gökyüzüdür, tespit yalnız orada aranır. Çatı ve direklerden gelen yanlış alarmı keser.
- `--manzara`: beyaz yerler kıpırdamayan ufuk ya da çatı çizgisidir. Pencere ve sokağı beyaz yapma. Telefon çekim sırasında
  oynarsa komut bunu fark eder, yalnız öncesini kullanır ve sonrasında "bilinmeyen cisim" demez.

Kalibrasyon güvenilirse `data/saha/sonuc/oturum.json` da yazılır. Arayüzde "Oturum dosyası aç" düğmesiyle seçince kayıt
ekranda oynar. Dosya tarayıcıdan dışarı gönderilmez.

## Canlı izleme
Kalibrasyon güvenilir çıkınca `data/saha/sonuc/kalibrasyon.json` da yazılır. Canlı komut onunla başlar:

```powershell
cd ui; npm run build; cd ..
uv run gokgoz canli --kaynak "rtsp://KAMERA_ADRESI" --sure 2
```

Komutun yazdığı `http://127.0.0.1:8090` adresini tarayıcıda aç. Ekran yalnız bu bilgisayardan görünür.

- **Aynı kamera, aynı ayar, aynı yer:** kalibrasyon videosu canlı izlenecek kameradan, aynı çözünürlük ve yakınlaştırmayla
  çekilmeli; kamera arada oynamamalı. Telefonun video kaydıyla canlı yayın uygulaması farklı kırpabilir; bu durumda yayının
  kaydını `isle` komutuna ver.
- Konum `isle` komutundaki gibi `GOKGOZ_LAT` ve `GOKGOZ_LON` ortam değişkenlerinden okunur.
- Şifreli RTSP adresini komuta sen yaz; projeye kaydetme.
- En çok 5,5 saat çalışır (günlük uçuş verisi hakkı). Ekran son 30 dakikayı gösterir; komut bitince bu bölüm
  `data/canli/oturum.json` dosyasına yazılır.
- Kameranın bilinen gecikmesi varsa `--gecikme 0.8` gibi ver.

Gerçek kamerayla henüz denenmedi ([ADR 14](adr/0014-canli.md)).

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
