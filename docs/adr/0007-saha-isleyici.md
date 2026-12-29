# ADR 7: Saha videosu işleyicisi

Tarih: 2026-12-29. Kod ve ölçüm yapılmadan önce yazıldı.

## Karar
`gokgoz isle`: video, başlangıç zamanı, kaba yön ve uçuş verisini alır; tespit, piksel izi, kalibrasyon ve güven kararı üretir.
Konum yalnız ortam değişkeninden okunur ve çıktıya yazılmaz.

## Sınama
Gerçek Ankara yörüngelerinden 4K **video dosyası** çizilir (sıkıştırma dahil) ve işleyiciye yalnız dosya verilir. Kuzeye bakan
4 ayrı kamera, 1'er saat, saniyede 1 kare. Gökyüzü ve uçak lekesi yapaydır; bu sahada çalıştığını **göstermez**, hattın uçtan
uca doğru bağlandığını gösterir.

## Ölçüt
- **F-a:** 4 denemenin en az 3'ü güvenilir çözüm verir ve güvenilir olanların hepsinde medyan yön hatası ≤ 2,5 mrad.
- **F-b:** güvenilir çözümlerde yanlış uçuş eşleşmesi 0.
