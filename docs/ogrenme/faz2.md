# Faz 2: Kayıt ve yeniden oynatma

## Ne yaptık
Kamera kareleri ve uçak konumları iki ayrı saatle gelir. İkisini tek bir olay dizisi olarak diske yazıyoruz ve aynı
diziyi sonradan birebir geri okuyabiliyoruz. Kod: `src/gokgoz/record.py`.

## Fikirler
- **Yalnız ekleme.** Her olay bir satırdır ve sonuna eklenir. Elektrik kesilirse en fazla son satır yarım kalır.
- **Satır denetimi.** Her satırda CRC-32 bulunur. Tutmayan satır atlanır ve sayılır, okuma durmaz.
- **İki saat.** Duvar saati ileri geri sıçrayabilir. Olay sırasını hiç geri gitmeyen saat (monotonic) belirler.
- **Bekleme.** Sunucu "çok istek" derse süre katlanarak artar. Hemen yeniden denemek engellenme sebebidir.

## Karar
Görüntü depoya girmez, yalnız yerelde durur. Neden: komşular, konum ve kişisel veri.

## Mülakat soruları
1. Duvar saati yerine neden monotonic saat kullandın? *NTP düzeltmesi sırayı bozabilir.*
2. CRC neyi yakalar, neyi yakalayamaz? *Rastgele bozulmayı yakalar; bilerek yapılan değişikliği yakalamaz, onun için imza gerekir.*
3. Aynen yeniden oynatma neye yarar? *Aynı hatayı tekrar üretmeye ve kod değişince farkı ölçmeye.*
4. Kayıt sırasında disk dolarsa? *Yazma hatası görünür olmalı; sessizce kare düşürmek en kötüsüdür.*
5. ADS-B verisi ağdan 2-5 saniye geç gelirse? *Mesajın kendi zaman damgasını kullanırım, varış zamanını değil. Kalan fark kalibrasyonda kestirilir.*
