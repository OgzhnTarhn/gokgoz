# ADR 14: Canlı izleme

Tarih: 2026-12-31. Canlı kamerayla denenmeden **önce** yazıldı.

## Karar
`gokgoz canli` kamerayı okur, en yeni kareyi işler ve ekranı yalnız bu bilgisayara (127.0.0.1) yayınlar.
- **Güvenilir kalibrasyon şart.** `gokgoz isle` güvenilir bulursa `kalibrasyon.json` yazar; canlı komut onsuz başlamaz. Kamera aynı
  kamera olmalı ve yerinden oynamamış olmalı.
- **Saat farkı taşınmaz.** Kayıttaki saat farkı elle yazılan başlangıçtan gelir, canlıda anlamsızdır. Sıfır alınır, belirsizliği
  0,5 saniye kabul edilir; bilinen kamera gecikmesi `--gecikme` ile verilir.
- Kare yetişmezse atlanır, kuyruk birikmez. Son 30 dakika bellekte tutulur.
- Sağlık, biten her izin uçuşla farkından ve verilirse manzara maskesinden denetlenir. Kayma bulunursa yeniden kalibrasyona
  kadar "bilinmeyen cisim" denmez.
- Günde 500 istek hakkı yüzünden çalışma süresi en çok 5,5 saattir; daha uzunu 45 saniyelik veri yaşı sınırını aşar.
- Tespit Python ile yapılır. C++ motorunu bağlamak ayrı iş.

## Ölçüt
- **L-a:** bir saha videosu canlı kaynak gibi oynatılınca, toplu işlemeyle aynı anda görünen izlerin en az %95'inde kimlik aynı.
- **L-b:** 2 saat kesintisiz çalışır; bellek ilk 35 dakikadan sonra en çok 100 MB büyür, kare gecikmesinin p95'i 2 saniyeyi aşmaz.
