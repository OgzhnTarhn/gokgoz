# ADR 1: Kabul ölçütleri

Tarih: 2026-12-28. Ölçümlerden **önce** yazıldı. Sonradan değiştirilmez; tutmayan ölçüt "tutmadı" diye raporlanır.

## Faz 2, kayıt
- Kayıt ve yeniden oynatma bit düzeyinde aynı olay dizisini verir.
- Bozuk satır, bağlantı kopması, istek sınırı ve saat sıçraması testte benzetilir, kayıt durmaz.
- Gözetimsiz kayıt 2 saat sürer.

## Faz 3, kalibrasyon (gerçek Ankara yörüngeleri, benzetim kamerası, kalibrasyona girmeyen uçuşlar)
- K-a: kuzey yönünde 3 saat gözlemle açısal hata medyanı ≤ 1,0 mrad, %90'lık ≤ 2,5 mrad.
- K-b: uçuşların %10'unda sahte konum varken medyan ≤ 1,5 mrad.
- K-c: bildirilen %95 belirsizlik bölgesi gerçek hatayı en az %90, en çok %99 oranında kapsar.
- K-d: 0,5° ani kayma, medyan ≤ 5 uçakta fark edilir; yanlış alarm 7 benzetim gününde ≤ 1.

## Faz 4, etiket hatası deneyi (AOT, ufuk üstü uçak ve helikopter, uçuşa göre ayrım)
- Ana ölçüm: görüntü başına 0,1 yanlış alarmda recall. Eşleşme: tahmin merkezi hedef merkezine ≤ 8 piksel.
- D-a: temiz etiketli model klasik yöntemi (top-hat) en az 10 puan geçer.
- Hipotez H1: 4 piksele kadar sistematik kayma recall'u 5 puandan az düşürür.
- Hipotez H2: 16 piksel ve üstü kayma recall'u 20 puandan fazla düşürür.
- Hipotez H3: etiketi görüntüdeki yerel tepeye oturtmak 16 pikselde kaybın en az yarısını geri kazandırır.
- Her koşul 3 tohum. Test seti yalnız son ölçümde kullanılır, ayar doğrulama setinde yapılır.

## Faz 5, takip
- T-a: tespit olasılığı 0,8 ve kare başına 1 yanlış tespitte, izlenen uçakların ≥ %90'ında kimlik değişmez.
- T-b: ortalama NEES, serbestlik derecesine bölününce 0,8-1,25 aralığındadır.

## Faz 6, C++ motoru
- C-a: Python ile tespit konumu farkı ≤ 0,1 piksel, puan farkı ≤ 0,001.
- C-b: 2448x2048 gri karede uçtan uca p95 ≤ 250 ms (işlemci, 4 çekirdek).
- C-c: takip çıktısı Python ile 1e-6 içinde aynıdır.

## Faz 7, arayüz
- Üç görev klavyeyle tamamlanır; axe denetiminde ciddi ihlal yok.
