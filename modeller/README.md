# gokgoz_w8.onnx

Küçük uçak ve helikopter için nokta dedektörü (8 kanal). ADR 4 kuralıyla doğrulama setinde seçildi; tohum 0.

- Eğitim: AOT, ufuk üstü hedefler, temiz etiket (CDLA-Permissive-1.0). Tarif: `tools/etiket_deneyi.py temiz --genislik 8`.
- Test: görüntü başına 0,1 yanlış alarmda recall %55,7 (3 tohum ortalaması, 847 kare).
- Girdi `contrast`: `PointNet.contrast` ya da C++ `local_contrast` çıktısı, ham görüntü değil. Boyut 4'ün katı.
- Çıktı `out`: ısı (logit), dx, dy; adım 4.
- **Kullanılmaması gereken yer:** drone, kuş ya da yerden çekilmiş görüntü. Bunlarda ölçülmedi.
