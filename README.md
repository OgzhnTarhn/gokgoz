# GÖKGÖZ

[English](README.en.md)

Gökyüzüne bakan bir kameranın yönünü, konumunu yayınlayan uçaklardan (ADS-B) kendisi bulan ve **ne zaman yanıldığını
söyleyen** gözetleme sistemi. Yalnız algılar ve izler; angajman ya da karıştırma işlevi yoktur.

> **Neyin gerçek olduğu.** Uçak yolları gerçek Ankara trafiği. Kamera ve tespitleri benzetim. Dedektör deneyi gerçek
> görüntüde (AOT). Kendi kameramızla saha kaydı **henüz yok**. Drone ile hiçbir ölçüm yapılmadı.

![Operatör ekranı: konum yayınlamayan bir cisim, kararın gerekçesi, zaman şeridi ve olaylar](docs/ekran.jpg)

*Demo oturumu: uçak yolları gerçek, kamera ve tespitler benzetim. Kahverengi bant uçuş verisinin kesildiği, kırmızı bant
sistemin kameranın kaydığını anladığı süredir.*

## Neler yapar

| Parça | Ne yapar | Nerede denendi |
|---|---|---|
| Kalibrasyon | Kamera yönünü uçaklardan bulur, belirsizse reddeder | Gerçek yörünge, benzetim kamera |
| Sağlık izleme | Kameranın kaydığını geçen uçuşlardan anlar | Gerçek yörünge, benzetim kayma |
| Tespit ve takip | Birkaç piksellik cisimleri bulur ve izler | Havadan çekilmiş gerçek görüntü |
| Kimlik | Cismi yayın yapan uçakla eşler; olmuyorsa nedenini yazar | Benzetim; geçmiş uçuş verisiyle oynatma |
| `gokgoz isle` | Sabit kamera videosundan kalibrasyon ve ekran oturumu çıkarır | Bir saatlik **yapay** 4K video |
| `gokgoz canli` | Aynı işi canlı kamerada yapar | Kayıtlı tespitler gerçek zamanda oynatıldı; **gerçek kamera yok** |

## Soru

Uçağın yeri bilinince kamera kalibre edilir, görüntü de elle uğraşmadan etiketlenir. Peki zincirin sonunda ne kalır?

```text
trafik  ->  kalibrasyon hatası  ->  etiket hatası  ->  dedektör kaybı
                 ^
        sağlık izleyicisi: "kamera kaydı, yönlere güvenme"
```

ADS-B ile kamera kalibrasyonu yeni değil; Galileo Project (arXiv:2411.07956) bunu yaptı. Burada eklenen, zincirin her
halkasını önceden yazılmış ölçütlerle ölçmek ve sistemin kendi hatasını fark etmesini sınamak.

## Sonuçlar

Ölçütler ölçümden önce `docs/adr/` altına yazıldı. Tablo `docs/sonuclar/` içindeki dosyalardan üretilir.

<!-- sonuc:bas -->
| Kod | Ölçüm | Ölçüt | Sonuç | |
|---|---|---|---|---|
| K-a | 3 saatte kamera yönü hatası | medyan ≤ 1,0; p90 ≤ 2,5 mrad | 0,32; 0,64 mrad | geçti |
| K-b | Uçuşların %10'u sahte konumlu | medyan ≤ 1,5 mrad | 0,32 mrad | geçti |
| K-c | Bildirilen %95 bölgenin gerçek kapsaması | %90-99 | merkez %96,7, köşe %94,2 | geçti |
| K-d | 0,5° kaymayı fark etme; yanlış alarm | ≤ 5 uçak; ≤ 1 / 7 gün | 3 uçak; 0,36 (üst sınır 0,53) | geçti |
| G-a | Güvenilir denen çözümde 5 mrad üstü hata | ≤ %1 | 601 çözümde 0 | geçti |
| G-b | Eşiğin koruduğu 3 saatlik çözüm | kuzey ≥ %95; güney ≥ %80 | %100; en az %90 | geçti |
| D-a | Dedektör, klasik yönteme göre (test seti) | ≥ 10 puan fark | %57,1 ve %0,2 | geçti |
| H1 | 4 piksel sabit etiket kaymasının bedeli | < 5 puan | 0,6 puan | geçti |
| H2 | 16 piksel sabit etiket kaymasının bedeli | > 20 puan | 57,1 puan | geçti |
| H3 | Etiketi tepeye oturtmanın geri kazandırdığı | ≥ %50 | %67 | geçti |
| T-a | Kimliği hiç değişmeden izlenen uçak | ≥ %90 | %93,8 | geçti |
| T-b | Filtrenin dürüstlüğü (NEES / serbestlik) | 0,8-1,25 | 0,95 | geçti |
| S-a | Gerçek dizide takip, tek kareye göre (test) | ≥ 5 puan fark | %63,7 ve %55,9 | geçti |
| S-b | Gerçek dizide tek kimlikle izlenen hedef | ≥ %80 | %100 (32/32) | geçti |
| C-a | C++ ile Python farkı (tam model) | ≤ 0,1 px; ≤ 0,001 | 0,0001 px; 0,00001 | geçti |
| C-b | 2448x2048 kare, 4 çekirdek, p95 (tam model) | ≤ 250 ms | 525 ms | **tutmadı** |
| C-a | C++ ile Python farkı (hızlı model) | ≤ 0,1 px; ≤ 0,001 | 0,0002 px; 0,00001 | geçti |
| C-b | 2448x2048 kare, 4 çekirdek, p95 (hızlı model) | ≤ 250 ms | 228 ms | geçti |
<!-- sonuc:son -->

### Ne öğrendik

Test seti, 847 gerçek kare, görüntü başına 0,1 yanlış alarm, 3 tohum. Test etiketi her koşulda temizdir.

| Eğitim etiketi | Bulunan cisim (≤ 8 px) | ≤ 32 px | Bilinen kayma geri çıkarılınca (≤ 8 px) |
|---|---|---|---|
| Temiz | %57,1 | %57,2 | |
| 4 px, hep aynı yöne | %56,6 | %56,7 | %56,7 |
| 8 px, hep aynı yöne | %7,4 | %58,1 | %58,1 |
| 16 px, hep aynı yöne | %0,0 | %56,9 | %58,7 |
| 8 px, uçuştan uçuşa değişen yön | %2,6 | %7,7 | çıkarılamaz |
| 16 px, sabit, görüntüdeki tepeye oturtulmuş | %38,3 | %42,0 | |
| Uçuşların yarısı etiketsiz | %21,4 | %21,4 | |

1. **Sabit kayma cismi değil, yerini bozar.** 16 piksel kayık etiketle eğitilen model cisimleri yine buluyor, hepsini 16
   piksel yanda gösteriyor. Kayma bilinirse kayıp geri gelir.
2. **Asıl zararı tutarsız kayma verir.** Yön uçuştan uçuşa değişince 8 piksel bile modeli çökertir.
3. **Etiketsiz uçak pahalı.** Uçuşların yarısını etiketlememek yaklaşık 36 puan kaybettirir; model onları arka plan sayar.
4. **Zincir iyimser bir varsayımla kapanıyor.** Benzetim kamerasında 1 mrad yaklaşık 3 pikseldir. 3 saatlik kalibrasyonun medyan hatası (0,32 mrad)
   1 piksel eder, etkisiz bölgede kalır. 0,5° kamera kayması ise yaklaşık 26 pikseldir ve etiketi kullanılmaz yapar.
   Varsayım şu: 4 pikseli aşan geçişlerin %80'i iz bırakır. Dedektör küçük cisimlerde bundan çok daha zayıf (aşağıdaki tablo),
   yani gerçek hata 0,32 mrad'dan büyük olabilir. Ölçümü [ADR 10](docs/adr/0010-zinciri-baglama.md) tanımlıyor, henüz yapılmadı.
5. **Zayıf nokta 0,1°.** Yaklaşık 5 piksellik bu kayma, etiketin bozulmaya başladığı 4-8 piksel aralığındadır, ama izleyici onu bir günde 60 denemenin yalnız
   32'sinde fark etti.

Dedektörün tek karede bulduğu cisimler, boyuta göre (aynı test seti, görüntü başına 0,1 yanlış alarm):

| Cismin boyutu | Tam model | Hızlı model (kullanılan) |
|---|---|---|
| 8 pikselden küçük | %13,5 | %15,3 |
| 8-16 piksel | %53,6 | %51,8 |
| 16 piksel ve üstü | %63,6 | %62,2 |

Dürüstlük notları: K-c ilk ölçümde tutmadı (%87,8-89,5); belirsizlik 1,5 ile büyütüldü ve hiç görülmemiş bir günde yeniden
sınandı ([ADR 3](docs/adr/0003-kapsama-duzeltmesi.md)). H1'in farkı 0,55 puan ama %95 aralığı -3,1 ile 6,0 arası; yani 5 puanlık
sınır kesin biçimde dışlanmış değil. Hızlı modelin 228 ms'si makine boşken ölçüldü;
aynı bilgisayarda başka işler çalışırken p95 773 ms'ye çıktı, yani 250 ms için işlemcinin boş olması gerekir. Kural gereği
kullanılan model hızlı olandır ([ADR 4](docs/adr/0004-hizli-model.md)). 8 piksel eşiğinde 16 pikselin sıfır vermesi tanım gereğidir, bilgi veren sütunlar
sağdakilerdir.

## Çalıştırma

Operatör ekranı (yalnız Docker gerekir):

```powershell
docker compose up --build
```

Sonra <http://127.0.0.1:8080>. Kısayollar: `B` sonraki bilinmeyen cisim, `O` oynat ya da duraklat.

Kendi videonu işlemek ya da kamerayı canlı izlemek için adımlar, güvenlik ve gizlilik kuralları
[docs/SAHA_KAYDI.md](docs/SAHA_KAYDI.md) içindedir. Kamera yalnız gökyüzünü görmeli; canlı ekran yalnız aynı bilgisayardan açılır.

Geliştirme:

```powershell
uv sync --group train
uv run pytest -q
```

C++ testleri: önce `docker build -t gokgoz-cpp -f docker/cpp.Dockerfile docker`, sonra `bash tools/cpp_test.sh`.

## Klasörler

| Yol | İçerik |
|---|---|
| `src/gokgoz` | Geometri, kalibrasyon, sağlık izleme, tespit, takip, kimlik, kayıt |
| `cpp` | Aynı tespit ve takip hattının C++20 sürümü (ONNX Runtime) |
| `ui` | Operatör ekranı (Next.js, statik) |
| `tools` | Ölçümleri üreten betikler |
| `docs/adr` | Önceden yazılmış ölçütler ve değişiklik gerekçeleri |
| `docs/ogrenme` | Matematiğin sade anlatımı |

## Sınırlar

- Benzetim kamerası gerçek merceğin, sisin, titreşimin ve bulutun hatasını içermez. Trafik sayıları üst sınırdır.
- Dedektör, havadan çekilmiş gri görüntüyle eğitildi. Yerdeki renkli kamerada yeniden ölçülmesi gerekir.
- Trafik azsa hata büyür: güneybatıya bakan kamerada 3 saatlik hata kuzeyin 4 katı ve eşiksiz 56 çözümün 2'si yanlıştı. Artık belirsizliği
  2 mrad'ı aşan çözüm reddediliyor ([ADR 5](docs/adr/0005-guven-esigi.md)); bu yönlerde daha uzun kayıt gerekir.
- Tespit ve takip gerçek görüntüde birlikte yalnız 5 saniyelik, havadan çekilmiş dizilerde ölçüldü; 46 hedefin 14'ü
  izlenemedi ([ADR 6](docs/adr/0006-gercek-dizide-takip.md)). T-a ve T-b benzetim tespitleriyledir.
- Canlı izleme gerçek kamerayla denenmedi. Uçuş verisi en sık 15 saniyede bir gelir; kesinti sırasında ilk kez görülen bir uçak
  kısa süre "bilinmeyen" görünebilir ([ADR 14](docs/adr/0014-canli.md)).
- Tek kamera uzaklık ölçemez. Uzaklık yalnız uçağın kendi yayınından gelir.
- "Bilinmeyen cisim", yalnız "bu yönde yayın yapan uçak bulunamadı" demektir. Sistem kuşu ayırt etmez, yalnız
  keskin dönüşü bildirir ([ADR 13](docs/adr/0013-hareket-ipucu.md)); yer kamerası
  doğrulama setinde dedektör kuşların %96'sına da tepki verdi.

## Atıf ve lisans

Uçak verisi [adsb.lol](https://www.adsb.lol/) (ODbL 1.0). Görüntüler Airborne Object Tracking (CDLA-Permissive-1.0).
Depo için henüz lisans seçilmedi. Ayrıntı ve önceki çalışmalar: [docs/LISANSLAR.md](docs/LISANSLAR.md), [docs/arastirma/A_akademik.md](docs/arastirma/A_akademik.md).
