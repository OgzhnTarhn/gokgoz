# ADR 13: Kuş kararı yerine hareket ipucu

Tarih: 2026-12-31. Kural hiçbir ölçümde denenmeden **önce** yazıldı.

## Sorun
Kuş konum yayınlamaz, ekranda "bilinmeyen cisim" olur. İlk plan, Svanström videolarında kuşların en az %70'ini ayıklayıp drone ve
uçakların en çok %5'ini kuş saymaktı.

## Neden vazgeçildi
Yalnız eğitim bölümünün etiketlerine bakıldı (12 uçak, 10 kuş, 22 drone, 6 helikopter klibi; 1 saniyelik pencerede düzgün yoldan
sapmanın cismin boyuna oranı):

| | Medyan | %90 |
|---|---|---|
| Uçak | 0,009 | 0,046 |
| Drone | 0,014 | 0,039 |
| Kuş | 0,049 | 0,080 |

- Dağılımlar örtüşüyor. Drone'ların %90'ını temiz bırakan sınır, kuşların ancak yarısından biraz fazlasını yakalar.
- Kamera cismi takip ediyor; ölçülen hareket cismin değil, cisim ile kameranın farkı. Bazı etiketler de ara değerle doldurulmuş.
- Kanat çırpma saniyede birkaç kez olur. Saha hattı saniyede bir kare işlediği için göremez.
- Bir drone'a "kuş" demek, projenin en tehlikeli hatası olur.

## Karar
Sistem "kuş" demez ve hiçbir cismi listeden çıkarmaz. Yalnız bilinmeyen cismin yanına hareket ipucu yazar. Ölçü, ivmenin hıza
oranıdır (1/s): uzaklık bilinmese de hesaplanır, çünkü ikisi de uzaklıkla aynı oranda küçülür.
- Yolcu uçağının olağan dönüşü en çok 0,05; kuş ve drone manevrası 0,2 ve üstü olabilir.
- Sınır **0,08 / sin(yükseklik açısı) + açısal hız**. Bölme, bize doğru uçan cismin hızının basık görünmesi içindir; ikinci terim,
  düz uçan yakın cismin görüntüdeki doğal ivmesi içindir. İz yüzlerce kez sınandığından gürültünün 4,5 katı pay bırakılır.
- Üç durum: "keskin dönüyor", "düz ilerliyor", "karar için erken" (6 saniyeden kısa iz).
- "Düz ilerliyor", kuş olmadığı anlamına gelmez; kuş da düz uçar. Ekran bunu söyler.

## Ölçüt
- **H-a (benzetim kamerası, gerçek Ankara trafiği):** uçak izlerinin en çok %2'si "keskin dönüyor" işareti alır.
- **H-b (saha):** deneme çekiminde elle ayrılan kuşlarda işaretin oranı yazılır. Ölçüt konmaz; önce veri gerekir.

## Sınırlar
- Çok keskin manevrada izleyici cismi kaybedebilir ve ipucu hiç üretilmez.
- Dik yatışlı küçük uçak ve helikopter de sınırı aşabilir; metin bu yüzden onları da sayar.
