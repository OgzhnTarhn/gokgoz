# ADR 2: Ölçütlerin netleştirilmesi

Tarih: 2026-12-28. Hâlâ hiçbir ölçüm yapılmadı. ADR 1 geçerlidir; bu belge açık bıraktığı yerleri kapatır.

**Kalibrasyon**
- "Açısal hata": aynı pikselin kestirilen ve gerçek kamerayla verdiği yönler arasındaki açı, görüntü üzerinde 9x9 ızgarada.
  Referans benzetim gerçeğidir; ADS-B konum hatası buna karışmaz.
- Kestirici, gerçek yörüngenin seyreltilmiş ve bozulmuş hâlini alır; ara değerleme hatası böylece sonuca girer.
- K-c kapsaması en az 300 bağımsız denemeyle ve %95 güven aralığıyla verilir.
- Dejenerelik testleri: tek yönlü trafik, az uçak. Belirsizlik bu durumlarda büyümek zorundadır.

**Sağlık izleme**
- K-d'ye ek olarak 0,05°, 0,1°, 0,2° ve 1° kaymalar da ölçülür. Gecikme ve yanlış alarm aynı eşikte verilir.
- Yanlış alarm oranı en az 90 benzetim gününde ölçülür ve üst güven sınırı yazılır.

**Etiket hatası**
- Eşleşme eşiği 8 pikselken 16 piksellik sabit kaymanın recall'u çökertmesi büyük ölçüde tanım gereğidir. Bu yüzden recall
  4, 8, 16 ve 32 piksel eşiklerinde verilir. Test etiketi her zaman temizdir.
- Kontroller: (a) her uçuşta aynı yönlü sabit kayma, (b) aynı büyüklükte rastgele yönlü kayma, (c) tepeye oturtmanın
  temiz etikete uygulanması, (d) tahminden bilinen kaymanın geri çıkarılması.
- Güven aralığı uçuş bazlı bootstrap ile, tohum değişkenliği ayrıca verilir.

**Takip**
- NEES yalnız ortalama ile değil, %95 sınırı dışında kalan iz oranıyla birlikte verilir.
