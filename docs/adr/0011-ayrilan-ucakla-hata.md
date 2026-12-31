# ADR 11: Gerçek kayıtta hatayı ayrılan uçaklarla ölçme

Tarih: 2026-12-31. Hiçbir kayıtta denenmeden **önce** yazıldı.

## Sorun
Sahada kameranın gerçek yönü bilinmiyor. `gokgoz isle` yalnız kendi belirsizliğini bildiriyor, hatasını ölçmüyor.

## Karar
Her uçak sırayla dışarıda bırakılır, kamera kalan uçaklarla yeniden çözülür ve dışarıda kalan uçağın yönü tahmin edilir.
- Ayırma uçağa göredir: aynı uçağın bütün izleri birlikte dışarıda kalır. Uçak başına en uzun iz sayılır.
- Kalan uçak 3'ten azsa ölçüm yapılmaz. Yeniden çözüm oturmazsa o uçak "çözülemedi" diye sayılır, gizlenmez.
- Kalibrasyonun aykırı bulup attığı uçaklar da ölçüme girer. Hiçbir uçuşla eşleşmeyen izlerin sayısı ayrıca yazılır.
- Beklenen hata; kalibrasyon, ADS-B konumu, gecikme ve cisim merkezi belirsizliklerinin toplamıdır. 60 metrelik konum hatası
  15 km'de 4 mrad eder, yani tek uçaktaki sapma kameranın kendi hatasından büyük olabilir.

## Ölçüt
- **V-a (benzetim videoları, ADR 7 test videoları):** bütün videolarda toplanan uçakların en az %80'i, bildirilen %95 bölgenin
  içinde. Sınır %95 değil, çünkü uçak sayısı az ve sahte konumlu uçak da sayılıyor.
- **V-b (saha, 3 saatlik kayıt, bir kez):** en az 5 uçak ölçülebilmiş ve en az %80'i bölgenin içinde. Tutmazsa öyle yazılır.

## Sınırlar
- Hangi izin hangi uçuşa ait olduğu bütün uçaklarla yapılan ilk çözümden gelir; yanlış eşleşmeyi bu ölçüm tek başına yakalamaz.
- Bütün uçaklarda ortak olan bir ADS-B gecikmesi, saat farkı gibi görünür ve hatada çıkmaz.
