# GÖKGÖZ

Gökyüzüne bakan bir kameranın yönünü, konumunu yayınlayan uçaklardan (ADS-B) kendisi bulan ve **ne zaman yanıldığını
söyleyen** gözetleme sistemi. Yalnız algılar ve izler; angajman ya da karıştırma işlevi yoktur.

> **Neyin gerçek olduğu.** Uçak yolları gerçek Ankara trafiği. Kamera ve tespitleri benzetim. Dedektör deneyi gerçek
> görüntüde (AOT). Kendi kameramızla saha kaydı **henüz yok**. Drone ile hiçbir ölçüm yapılmadı.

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
| K-d | 0,5° kaymayı fark etme; yanlış alarm | ≤ 5 uçak; ≤ 1 / 7 gün | 3 uçak; 0,44 (üst sınır 0,67) | geçti |
| T-a | Kimliği hiç değişmeden izlenen uçak | ≥ %90 | %93,8 | geçti |
| T-b | Filtrenin dürüstlüğü (NEES / serbestlik) | 0,8-1,25 | 0,95 | geçti |
<!-- sonuc:son -->

<!-- bulgu -->

## Çalıştırma

Operatör ekranı (yalnız Docker gerekir):

```powershell
docker compose up --build
```

Sonra <http://127.0.0.1:8080>. Kısayollar: `B` sonraki bilinmeyen cisim, `O` oynat ya da duraklat.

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
- Uçakların çoğu tek yönden geçiyorsa hata büyür: güneybatıya bakan kamerada kuzeyin birkaç katı.
- Tek kamera uzaklık ölçemez. Uzaklık yalnız uçağın kendi yayınından gelir.
- "Bilinmeyen cisim", yalnız "bu yönde yayın yapan uçak bulunamadı" demektir.
- Saha adımları: [docs/SAHA_KAYDI.md](docs/SAHA_KAYDI.md).

## Atıf ve lisans

Uçak verisi [adsb.lol](https://www.adsb.lol/) (ODbL 1.0). Görüntüler Airborne Object Tracking (CDLA-Permissive-1.0).
Ayrıntı ve önceki çalışmalar: [docs/LISANSLAR.md](docs/LISANSLAR.md), [docs/arastirma/A_akademik.md](docs/arastirma/A_akademik.md).
