# ADR 3: Güven bölgesi düzeltmesi

Tarih: 2026-12-28. Doğrulama ölçümünden **önce** yazıldı.

## Sorun
K-c ilk ölçümde **geçmedi**: 400 denemede %95'lik bölgenin gerçek kapsaması merkezde %89,5 [86,1-92,3], köşede %87,8
[84,1-90,8]. Ölçüt %90-99. Yani sistem kendinden biraz fazla emin.

## Teşhis (ayrı geliştirme tohumları, 150 deneme)
- Uçuş başına uyumsuzluk (chi²/dof) ortalaması 0,95: gürültü büyüklüğü doğru, sorun orada değil.
- Kare Mahalanobis uzaklığının ortalaması 3,0; olması gereken 2. En büyükler 20-29: hata kalın kuyruklu.
- Uçuş kümeli sandviç kovaryans denendi, tek başına düzeltmedi (%87,3 / %89,3). Bırakıldı.

## Karar
Kovaryans sabit **1,5** katsayısıyla büyütülür (geliştirmede %96,0 / %94,7). Bu fiziksel bir model değil, deneysel ayardır.

## Doğrulama
Katsayı seçilirken hiç kullanılmamış bir günün (2026-12-21) trafiği ve yeni tohumlarla 400 deneme, bir kez koşulur.
Ölçüt değişmedi: %90-99. Geçmezse öyle yazılır; katsayı bu güne bakılarak yeniden ayarlanmaz.

## Sonuç (2026-12-28, bir kez koşuldu)
2026-12-21 trafiği, 400 deneme: merkez **%96,7** [94,5-98,3], köşe **%94,2** [91,5-96,3]. K-c **geçti**.
Medyan hata 0,32 mrad. Düzeltmesiz ilk ölçüm (`kalibrasyon_kapsama.json`) kayıtta duruyor.
