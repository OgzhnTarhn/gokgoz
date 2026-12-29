# ADR 5: Kalibrasyona ne zaman güvenilir

Tarih: 2026-12-29. Doğrulama ölçümünden **önce** yazıldı.

## Sorun
Az uçak geçen yönlerde bazı çözümler 5 mrad'dan fazla yanlış çıktı ve hiçbir uyarı verilmedi.

## Teşhis (geliştirme tohumları, güney/güneybatı/batı, 600 deneme)
464 çözümün 15'i yanlış, hepsi 1 saatlik kayıtta. Çoğu 2-3 uçakla çözülmüş ve bildirilen belirsizlik zaten büyük.
Yani sistem emin olmadığını biliyor ama söylemiyordu.

| Kural | Kalan çözüm | 5 mrad üstü |
|---|---|---|
| Kural yok | 464 | 15 |
| En az 8 uçak (DURUM'daki ilk fikir) | 159 | 0 |
| Bildirilen belirsizlik ≤ 2 mrad ve en az 3 uçak | 328 | 0 |

## Karar
Çözüm ancak **en az 3 uçak** ve merkezde bildirilen belirsizlik **≤ 2 mrad** ise "güvenilir" sayılır. Değilse kayda devam edilir.

## Ölçüt
Geliştirmede kullanılmayan gün (2026-12-21) ve yeni tohumlarla, yön başına 100 deneme, bir kez:
- **G-a:** güvenilir denen çözümlerin en çok %1'i 5 mrad'dan fazla yanlış.
- **G-b:** 3 saatlik kayıtta kural, çözümlerin en az %80'ini (güney yönleri) ve %95'ini (kuzey) korur.

Not: 2026-12-21 daha önce K-c için bir kez kullanıldı; bu kural o güne bakılarak seçilmedi.

## Sonuç (2026-12-29, bir kez koşuldu)
800 deneme, 692 çözüm, 601'i güvenilir. Güvenilir denenlerde 5 mrad üstü hata **0** (%95 üst sınır %0,6); eşiksiz 5 hatanın
beşi de elendi: G-a **geçti**. 3 saatlik kayıtta korunan: kuzey %100, güney %93, güneybatı %90, batı %100: G-b **geçti**.
Bedeli kısa kayıtta: güneyde 1 saatlik 57 çözümün yalnız 32'si güvenilir sayılıyor.
