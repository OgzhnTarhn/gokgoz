# Durum

Güncelleme: 2026-12-29. Yeni sohbet buradan başlasın. Kapsam `docs/KAPSAM.md`, ölçütler `docs/adr/`, sayılar README tablosu.

| Faz | Durum | Kanıt |
|---|---|---|
| 0 Araştırma | bitti | `docs/arastirma/` |
| 1 Kapsam | bitti, K2 seçildi | `docs/KAPSAM.md` |
| 2 Kayıt | bitti; 2 saat gözetimsiz, 14.400 kare, bozuk satır 0, iki oynatma aynı | `docs/sonuclar/kayit.json` |
| 3 Kalibrasyon ve sağlık | ölçütler tuttu (K-c ikinci denemede); güven eşiği eklendi | `kalibrasyon_*.json`, ADR 3 ve 5 |
| 4 Etiket hatası | H1, H2, H3 ve D-a tuttu; test seti bir kez kullanıldı | `etiket_test.json` |
| 5 Takip ve kimlik | T-a ve T-b tuttu (benzetim); S-a ve S-b tuttu (gerçek 5 sn'lik diziler) | `izleme.json`, `dizi_test.json`, ADR 6 |
| 6 C++ motoru | eşlik tuttu; süre README tablosunda | `cpp*.json`, ADR 4 |
| 7 Arayüz | bitti, axe ihlali yok | `DESIGN_RATIONALE_gokgoz.md` |
| 8 Paketleme | bitti | `compose.yaml`, `docs/VIDEO_SENARYOSU.md` |

2 saatlik kayıtta kamera yapay görüntü kaynağıydı, ADS-B gerçek canlı veriydi (449 yanıt, aralık medyan 16 sn, en çok 22,6 sn).
O koşuda yavaş ADS-B yanıtları kareleri bekletti (en uzun boşluk 8 sn). İstek ayrı iş parçacığına alındı ve testle korundu;
düzeltilmiş hâliyle canlı deneme 5 dakikadır, 2 saatlik koşu tekrarlanmadı.

## Eksikler, önem sırasıyla

1. **Saha kaydı.** Gerçek kamerayla hiçbir şey ölçülmedi. Adımlar: `docs/SAHA_KAYDI.md`.
2. **Yerden çekilmiş görüntü.** TartanAviation sunucusu 2026-12-29'da hâlâ yanıt vermiyordu. Açılınca dedektör orada ölçülmeli.
3. **Uzun gerçek dizi.** Tespit ve takip birlikte yalnız 5 saniyelik dizilerde ölçüldü.
4. **0,1° altı kayma.** Daha uzun pencere ya da ikinci bir referans (yıldız, ufuk) gerekir.
5. Kullanıcı testi ve ekran okuyucu denemesi yok.
6. Depo lisansı seçilmedi.

## Bir daha yapılmayacaklar

- Test setinde yeni ayar denenmez; kullanıldı. Yeni fikir için yeni bölüm ayrılır.
- AOT test dizileri de (ADR 6) kullanıldı; takip ayarı onlara bakılarak değiştirilmez.
- 1,5 katsayısı 2026-12-21 gününe bakılarak değiştirilmez.
