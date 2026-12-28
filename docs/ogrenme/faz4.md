# Faz 4: Etiket hatası dedektörü ne kadar bozar?

## Soru
Uçağın yerini ADS-B'den bilirsek görüntüyü elle etiketlemeye gerek kalmaz. Ama kalibrasyon biraz yanlışsa etiket de
kayar. Kaç piksellik kayma modeli bozar?

## Matematik, sade hâliyle
- Model her 4x4 piksellik hücreye "burada cisim var mı" puanı ve hücre içindeki küçük kaymayı verir.
- Cisimler görüntünün yaklaşık yüz binde biri kadar yer kaplar. **Odak kaybı** (focal loss) kolay boş hücrelerin sesini kısar.
- **Recall:** gerçek cisimlerin yüzde kaçı bulundu. Hep aynı bedelde ölçülür: görüntü başına 0,1 yanlış alarm.
- **Uçuş bazlı bootstrap:** aynı uçuşun kareleri birbirine benzer. Güven aralığı kareleri değil uçuşları yeniden seçerek
  hesaplanır, yoksa aralık yalancı biçimde dar çıkar.

## Deneyin mantığı
Sabit yön ile rastgele yön farklı şeyler ölçer. Kayma hep aynı yöndeyse model onu öğrenebilir: cismi bulur, yerini hep
aynı miktarda yanlış söyler. Kayma uçuştan uçuşa değişirse öğrenilecek tutarlı bir kural kalmaz. Bu yüzden iki kontrol
var: rastgele yön ve bilinen kaymayı tahminden geri çıkarma.

Sonuç sayıları `docs/DURUM.md` ve `docs/sonuclar/` içindedir.

## Mülakat soruları
1. Neden mAP değil? *Cisim 5-10 piksel; kutu örtüşmesi bir piksellik kaymada bile çöker. Operatör için anlamlı olan sabit yanlış alarmda bulunan orandır.*
2. 8 piksel eşiğinde 16 piksellik kayma zaten sıfır verir, sonuç önemsiz değil mi? *Tek başına öyle. Bu yüzden 4, 8, 16 ve 32 piksel eşikleri ile geri çıkarma kontrolü var.*
3. Veri havadan çekilmiş, senin kameran yerde. *Doğru, sayılar doğrudan taşınmaz. Taşınan şey etiket hatasının etkisinin biçimidir; saha verisiyle yeniden ölçülmeli.*
4. Neden hazır YOLO değil? *Hedefler birkaç piksel, kutuya ihtiyaç yok. Ayrıca Ultralytics AGPL lisanslıdır, kapalı üründe sorun çıkarır.*
5. Test setini kaç kez kullandın? *Bir kez, en sonda. Bütün ayarlar doğrulama setinde yapıldı.*
