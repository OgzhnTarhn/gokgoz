# Faz 5: Açısal takip ve kimlik

## Matematik, sade hâliyle
- Tek kamera uzaklığı göremez. Bu yüzden durum metre değil açıdır: azimut, yükseklik ve ikisinin hızı.
- **Kalman filtresi** iki bilgiyi birleştirir: "geçen hıza göre burada olmalı" ve "ölçüm burada". Hangisi daha kesinse
  ona yaklaşır. Kamera denklemi doğrusal olmadığı için o noktadaki eğimi (Jacobian) kullanır: genişletilmiş Kalman.
- **Kapı:** ölçüm, beklenen yerden kendi belirsizliğine göre çok uzaksa (chi-kare 13,8, yaklaşık binde bir) o ize ait
  sayılmaz.
- **Atama:** birden çok iz ve ölçüm varken toplam uzaklığı en küçük yapan eşleşme bulunur (Macar yöntemi ailesi).
- **NEES:** filtre "hatam şu kadar" der. Gerçek hatanın karesi buna bölünür. Ortalama 1 ise filtre dürüsttür; büyükse
  kendine fazla güvenir, küçükse gereğinden çekingendir.

## "Bilinmeyen cisim" ne zaman denir?
Hiçbir uçak yakın değilse, uçuş verisi tazeyse **ve** kamera kaymamışsa. İki uçak yakınsa "belirsiz", veri kesikse "uçuş
verisi yok", kamera kaymışsa "doğrulanamıyor" denir. ADS-B yayınlamamak kötü niyet kanıtı değildir.

## Bulgu
Demo oturumunda kamera kaydıktan sonra, alarm gelene kadar geçen sürede tanınan uçaklar "bilinmeyen" göründü. Yani
sağlık alarmının gecikmesi doğrudan yanlış iddiaya dönüşüyor.

## Mülakat soruları
1. NEES ile NIS farkı? *NEES gerçek durumu ister, yalnız benzetimde ölçülür. NIS yalnız ölçümle hesaplanır, sahada da izlenir.*
2. Pd 0,6'da NEES 0,77 çıktı, ne demek? *Filtre belirsizliğini olduğundan büyük bildiriyor. Ölçütün altında; ama ölçüt Pd 0,8 içindi.*
3. Tepe noktasında azimut patlaması? *cos(yükseklik) sıfıra gider. Benim görüş alanım 50 derecenin altında; tepeye bakacaksa birim vektör durumu gerekir.*
4. Neden JPDA ya da MHT değil? *Kare başına 1-5 yanlış tespitte genel en yakın atama ölçütü geçti. Yoğun sahnede yeniden bakılır.*
5. Tek kamerayla uzaklık bulunur mu? *Sabit kameradan düz giden cisimde hayır; ölçek belirsizdir. İkinci kamera ya da ADS-B gerekir.*
