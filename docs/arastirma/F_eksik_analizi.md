# F: Eksik analizi, şüpheci hakem

| # | İtiraz | Cevap |
|---|---|---|
| 1 | ADS-B ile kamera kalibrasyonu yapıldı (Galileo 2024 ve 2026, MWIR çalışması Kasım 2026). | **Haklı, kapsam değişti.** Kalibrasyon katkı değil araçtır. |
| 2 | "ADS-B etiketiyle yeniden eğit" fikri 2022'de yazıldı (2207.01927). | **Haklı.** Fikir değil, etiket hatasının modele etkisinin ölçümü katkı sayılır. Bunu ölçen çalışma bulamadık. |
| 3 | ADS-B "doğru cevap" değildir: gecikme -0,2 ile +0,4 sn, NACp 8'de 93 m, GNSS karışması. | **Haklı.** EASA listesinde Ankara FIR karışmada 1. sırada (09.12.2026). ADS-B gürültülü ölçüm olarak modellenir, bozuk uçuş ayıklanır. |
| 4 | Saat farkı ile kamera yönü birbirine karışır; bütün uçaklar aynı yöne giderse ayrılamaz. | Haklı. Birlikte kestirilir; belirsizlik, uçuş yönü çeşitliliği azsa büyümek zorundadır. Testle gösterilir. |
| 5 | Yolcu uçağı büyük ve düz uçar; drone için hiçbir şey kanıtlamaz. | **Haklı.** "Drone tespit eder" denmez. Kalibrasyon ve sağlık izleme hedeften bağımsızdır, tespit sonucu uçakla sınırlıdır. |
| 6 | Tek kamera mesafe ölçmez. | Haklı. Mesafe iddiası yok; takip açısal uzayda. |
| 7 | Kendi sahandan veri yok. | **Haklı ve açık.** Gerçek görüntü AOT'tan (havadan kamera), gerçek yörünge Ankara'dan, kamera modeli benzetim. Saha kaydı yapılana kadar her sonuçta yazılır. |
| 8 | Eşleşmeyen cisim yanlış alarm sayılırsa sonuç yanıltır. | Haklı. "Bilinmeyen" ayrı durumdur; etiketsiz uçak oranı da deneyde değişkendir. |
| 9 | Yalnız eşleşenlerle ölçülen hata iyimserdir (seçim yanlılığı). | Haklı. Kalibrasyonda kullanılmayan uçuşlarla ölçülür, eşleşme oranı hatayla birlikte raporlanır. |
| 10 | Benzetim kendi varsayımını doğrular. | Kısmen haklı. Üretici model kestiriciden zengin tutulur: gecikme, yanlış iz, spoofing, bozulma, kırılma kestiriciye söylenmez. |
| 11 | Operatörün bunu istediğine dair kanıt yok. | **Haklı.** Aradık, bulamadık. Değer önerisi "sensör sağlık izleme" olarak konur, talep iddia edilmez. |
| 12 | AOT havadan çekim, gri, 10 Hz; yer kamerasına aktarılmayabilir. | Haklı. Yalnız ufuk üstü hedefler kullanılır; alan farkı sınır olarak yazılır. Uygun set TartanAviation'dır ama sunucusu 23.12.2026'dan beri kapalı. |
| 13 | Büyük bir arayüz teknik katkıyı kanıtlamaz, zaman yer. | **Haklı.** Tek ekrana indirildi, emek gerçek zamanlı motora kaydı. |

## Gözden kaçanlar

- **GNSS karışması** görev tanımında yoktu; Ankara için birinci derece tasarım girdisi.
- **API sınırı:** adsb.lol canlı uç noktası günde 500 istek veriyor; saniyelik kayıt için kendi alıcısı gerekir.
- **Veri lisansı:** açık depoya yalnız adsb.lol (ODbL) örneği konabilir, OpenSky verisi konamaz.
- **Telefon saati:** dosya zamanı güvenilmez. Saat farkı kestirilen bir parametre olmalı.
- **Kırılma ve yer eğriliği:** 100 km'de yaklaşık 785 m alçalma; ihmal edilirse alçak açılarda hata kalibrasyona sızar.
- **Askeri bölge ve KVKK:** kamera yönü ve maske kayıttan önce kararlaştırılmalı (bkz. E raporu, hukuki danışmanlık değildir).

## Bir mühendis bunu neden kullansın?

> Sabit bir kameranın hâlâ doğru yere bakıp bakmadığını, sahaya kimseyi göndermeden, üstünden geçen uçaklarla
> sürekli ve sayısal bir güvenle söylemek için.

Bu cümle mantıklı bir gerekçedir; talep kanıtı bulamadık.
