# Faz 7: Operatör ekranı

## Ne yaptık
Tek ekran: solda kameranın gördüğü alan ve oturumun zaman şeridi, sağda kamera yönü, cisimler ve olaylar. Kararların
gerekçesi `DESIGN_RATIONALE_gokgoz.md` içindedir.

## Fikirler
- **Belirsizlik gizlenmez.** Sistem emin değilse "doğrulanamıyor" der.
- **Yalnız renge güvenilmez.** Her durumun kendi biçimi ve yazısı var.
- **Klavye.** Üç görev de fare olmadan yapılır.
- **Statik çıktı.** Ekran bir kayıt dosyasını oynatır; sunucu ve veritabanı gerekmez.

## Mülakat soruları
1. Neden gerçek zamanlı değil? *Gösterilecek canlı kamera henüz yok. Aynı kare biçimi canlı akıştan da beslenebilir.*
2. Alarm yorgunluğunu nasıl azaltırsın? *Yanlış alarm oranını ölçer, eşiği ona göre seçerim; belirsizi alarmdan ayırırım.*
3. Kontrastı nasıl doğruladın? *WCAG formülüyle hesapladım, ayrıca axe ile tarayıcıda denetledim.*
4. Kullanıcı testi yaptın mı? *Hayır. Bu açık bir eksiktir; tasarım gerekçesinde yazıyor.*
5. Harita neden yok? *Tek kamera uzaklık vermez. Haritada nokta göstermek olmayan bilgiyi varmış gibi sunar.*
