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
