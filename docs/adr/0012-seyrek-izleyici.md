# ADR 12: Küçük uçaklar için seyrek nokta birleştirme

Tarih: 2026-12-31. Hiçbir ölçümden **önce** yazıldı.

## Sorun
Saha izleyicisi bir izi 5 karenin 3'ünde görünce onaylıyor, 4 saniye görmeyince siliyor. 8 pikselden küçük uçak karelerin yaklaşık
%15'inde bulunuyor; bağımsız karelerde 5'te 3 olasılığı %3'ün altında. Kuralı gevşetmek yanlış tespitleri de iz yapar.

## Karar
İkinci bir izleyici (`gokgoz.weaklink`): iki noktadan başlar, yolu iki yöne uzatır ve 20 saniyeye kadar boşluk kabul eder.
Bir yol ancak **tesadüfen oluşması beklenmiyorsa** iz sayılır: yanlış noktalar kareye düzgün dağılmış olsaydı, bütün kayıtta bu kadar
iyi dizilmiş 0,1'den az yol beklenmeli. Sınır, kaydın kendi nokta yoğunluğundan hesaplanır; elle eşik seçilmez.

Bugünkü izleyici **varsayılan kalır**. Yenisi `gokgoz isle --izleyici seyrek` ile denenir.

## Ölçüt
ADR 10'un ana koşullarında, aynı tohum ve aynı tespitlerle, bir kez. Bağımsız ve kümeli tespitin ikisinde de:
- **S1:** 4-8 piksellik geçişlerin ize dönüşme oranı bugünkü izleyicinin en az 2 katı.
- **S2:** saatte en çok 4 sahte iz.
- **S3:** güvenilir denen çözümlerin en çok %1'i 5 mrad'dan fazla yanlış.
- **S4:** 8 piksel ve üstü geçişlerde dönüşme oranı bugünkünden 5 puandan fazla düşmez.

Dördü de tutarsa benzetimde varsayılan olmaya adaydır; son karar 30 dakikalık saha denemesinde verilir. Tutmazsa bugünkü kalır.

## Sıra
Önce ADR 7'nin saha videosu testi bugünkü izleyiciyle koşulur; bu ölçüm ondan sonra.

## Sınırlar
- Bulut kenarı gibi birlikte sürüklenen yanlış noktalar düzgün dağılmaz ve iz olabilir. Kıpırdamayanlar elenir.
- Dedektör eşiğini düşürmek (kare başına 1 yanlış) ayrı bir karardır; o eşikte boyuta göre başarı henüz ölçülmedi.
