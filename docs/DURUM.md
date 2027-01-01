# Durum

Güncelleme: 2027-01-01. Yeni sohbet buradan başlasın. Kapsam `docs/KAPSAM.md`, ölçütler `docs/adr/`, sayılar README tablosu.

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

## İkinci tur: kod hazır, test ölçümleri yapılmadı

Ölçümler bilgisayarı yorduğu için yarıda durduruldu. 2027-01-01'de saha videosunun dört denemesinden biri koşuldu (aşağıda);
manzara ve yer kamerası test setlerinde sonuç görülmedi.
Komutlar **tek tek** çalıştırılmalı.

| İş | Şimdiye kadar | Kalan komut |
|---|---|---|
| Saha videosu işleyicisi (`gokgoz isle`, ADR 7) | Dört yapay videodan **biri** koşuldu, sonuç aşağıda; F-a ve F-b dördünü ister, karar verilmedi | `uv run python tools/saha_video.py olc` |
| Manzaradan kayma (ADR 8) | Ayar kameralarında (4) hata medyanı 0,14 px, bulma en az %98,75; alarm en çok 30 günde 1,25, sınır 1. En oynak kamerada görüntü adım adım kayıyor, büyük olasılıkla kamera gerçekten oynamış | `uv run python tools/manzara_olcum.py test` |
| Dedektör yer kamerasında (ADR 9) | Doğrulama setinde uçak ve helikopter: havadan eğitilen %43, ek eğitimli %55, top-hat %15 | `uv run python tools/yer_deney.py olc --bolum test` |

Saha videosu kısa denemesi (1 saatlik yapay 4K video, 0 numara): kalibrasyon güvenilir, 26 uçuş eşleşti, yanlış eşleşme 0, medyan
yön hatası 0,31 mrad. Boyutu en az 4 piksel olan uçak örneklerinin %95'i bulundu. Ayrılan uçak denetiminde 24 uçağın 24'ü beklenen
bölgede, hata medyanı 1,19 mrad. İşlem 325 saniye sürdü. Gökyüzü ve uçak lekeleri yapay olduğundan bu bir saha başarısı değildir;
parçaların uçtan uca doğru bağlandığını gösterir.

Sonradan yaklaşan uçakların uzun izlerinin "düzgün değil" diye atıldığı bulundu ve düzeltildi. Aynı kayıtlı tespitlerle 28 uçuş
eşleşiyor, yanlış 0, medyan yön hatası 0,30 mrad. Hata bu videoda görülüp düzeltildiği için bu sayı bağımsız bir ölçüm değildir.

Canlı ekran 2027-01-01'de tarayıcıda denendi: aynı videonun kayıtlı tespitleri ve geçmiş uçuş verisi gerçek zamanda oynatıldı;
kamera ve dedektör devrede değildi. Uçuş verisi her 5 dakikada 45 saniye kesilince gerçek uçakların "bilinmeyen" göründüğü süre
126 saniyeden 56 saniyeye indi (yaklaşık 3150 iz saniyesi içinde). Kalanın 37 saniyesi geçmiş veride konumu tekrarlanan bir uçak,
gerisi kesinti sırasında ilk kez görülen ya da verisi geç gelen uçaklar.

Yer kamerası doğrulamasından iki not: kaçan uçakların neredeyse hepsi yoğuşma izi bırakan yüksek uçaklar ve model kuşların
%96'sına da tepki veriyor. Manzara testinde en az bir kamera yeterli gündüz karesi olmadığı için kurulamıyor; başarısız sayılacak.

Ölçümden sonra eklenen, yalnız birim testi olan özellikler: `isle` çekim sırasında kameranın oynadığını manzaradan anlar
(`--manzara`), güvenilir kayıt için ekran oturumu yazar; arayüz bu dosyayı açar ve gerçek kaydı benzetimden ayırır.
Demo 2027-01-01'de yeniden üretildi: `tools/demo_uret.py` artık ekranla aynı ortak çekirdeği kullanır, hareket ipucu da demoda.

## Üçüncü tur: benzetimi gerçeğe yaklaştırma

| İş | Durum | Kalan |
|---|---|---|
| Kalibrasyonu dedektörün ölçülmüş başarısına bağlama (ADR 10) | kod ve ölçüt hazır, **ölçülmedi** | `uv run python tools/kalibrasyon_olcum.py zincir --is 2`; sonra `--bolum yon`, gerekirse `--bolum sure` |
| Saha hatasını ayrılan uçakla ölçme (ADR 11) | kod ve ölçüt hazır, `isle` raporunda | Tek yapay videoda 24/24 uçak bölge içinde; V-a kararı için dört video gerekir |
| Seyrek gelen uçuş verisi | `gokgoz.traffic`: konum hızıyla ileri taşınır, belirsizliği yaşıyla büyür; 45 sn'den yaşlısı kullanılmaz. Yalnız birim testi var | Canlı komuta bağlandı; manevra payı gerçek trafikte ölçülmedi |
| Canlı izleme (ADR 14) | `gokgoz canli`: kamera, tespit, takip, kimlik, sağlık ve yerel ekran tek komutta; birim testi ve kayıtlı tespitlerle ekran denemesi var | Gerçek kamera ister; L-a ve L-b ölçülmedi |
| Kuş ayrımı yerine hareket ipucu (ADR 13) | Ekran "keskin dönüyor" ya da "düz ilerliyor" der, kuş kararı vermez; yalnız birim testi var | `uv run python tools/kalibrasyon_olcum.py hareket --deneme 40 --is 2`; kuş tarafı saha kaydı ister |
| Küçük uçakları takipte kurtarma (ADR 12) | `gokgoz.weaklink` hazır, **kapalı ve ölçülmedi**; `isle --izleyici seyrek` ile denenir | Saha videosu testinden ve ADR 10 ölçümünden sonra: `uv run python tools/kalibrasyon_olcum.py zincir --is 2 --izleyici seyrek` |

README'deki 0,32 mrad, geçişlerin %80'inin iz bıraktığı varsayımına dayanır ve ADR 10 ölçülünce yenilenecek.

## Eksikler, önem sırasıyla

1. **Saha kaydı.** Gerçek kamerayla hiçbir şey ölçülmedi. Adımlar: `docs/SAHA_KAYDI.md`. Önce hazır kayıt denenecek:
   [TartanAviation](https://github.com/castacks/TartanAviation), bir havalimanında sabit yer kameraları, kamera konumu ve uçuş
   kaydıyla (CC BY 4.0, 550 video, 3,5 TB; tek videoluk örnek 2 GB).
   - Sunucu 2027-01-01'de de kapalıydı ([arıza kaydı](https://github.com/castacks/TartanAviation/issues/14)). Hiçbir video indirilmedi.
   - Açılınca: önce örnek video, sonra aynı kamera ve aynı günden birkaç açık hava videosu. Ölçüt indirmeden önce ADR'ye yazılır.
   - Önce bakılacaklar: video saatinin dilimi, kameranın videolar arasında oynayıp oynamadığı, uçak sayısı.
   - Kendi kameramızın yerini tutmaz: uçaklar havalimanına yakın, görüntüdeki boyları daha büyük.
2. **İkinci turun üç test ölçümü** (yukarıda). Yer kamerası testi TartanAviation sunucusunu bekliyor.
3. **Uzun gerçek dizi.** Tespit ve takip birlikte yalnız 5 saniyelik dizilerde ölçüldü.
4. **0,1° altı kayma.** İkinci referans olarak manzara izleyicisi yazıldı, testi kaldı.
5. Kullanıcı testi ve ekran okuyucu denemesi yok.
6. Depo lisansı seçilmedi.

## Bir daha yapılmayacaklar

- Test setinde yeni ayar denenmez; kullanıldı. Yeni fikir için yeni bölüm ayrılır.
- AOT test dizileri de (ADR 6) kullanıldı; takip ayarı onlara bakılarak değiştirilmez.
- 1,5 katsayısı 2026-12-21 gününe bakılarak değiştirilmez.
