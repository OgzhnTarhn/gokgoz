# G: İkinci tur araştırma (2026-12-29)

## Bulgular
- **Saha videosunu işleyen araç yoktu.** Saha talimatı "videoyu koy" diyordu ama videodan kalibrasyona giden komut
  yazılmamıştı. Önceki eksik listelerinde de yoktu; en önemli açık buydu.
- **Yerden çekilmiş açık veri var:** [Svanström](https://github.com/DroneDetectionThesis/Drone-detection-dataset), CC0. 285 görünür
  ışık videosu, 640x512, uçak, helikopter, drone, kuş. ADS-B ve mesafe yok, yani kalibrasyon sınanamaz; dedektör sınanabilir.
- **Sabit kamera arşivi:** [SkyFinder](https://zenodo.org/records/5884485), CC BY 4.0. 53 web kamerası, yaklaşık bir yıl, günde
  yaklaşık beş kare, kamera başına gökyüzü maskesi. Kayma ölçümünü gerçek ışık ve hava değişiminde sınamaya yarar.
- **TartanAviation** sunucusu hâlâ kapalı.
- Küçük kayma için bilinen yol, durağan ve dokulu bir bölgeyi referans kareyle hizalamaktır
  ([faz korelasyonu](https://en.wikipedia.org/wiki/Phase_correlation)). Bunu ADS-B sağlık izlemesiyle birleştirip ölçen bir çalışma
  bu aramada çıkmadı; arama kısa olduğundan "yok" denemez.
- Telefonda sabitleme (EIS) ve kare zamanı hatası için ölçülmüş kaynak bulamadım. Saha talimatındaki "sabitlemeyi kapat" bu
  yüzden önlem olarak kalıyor.

## Plan, değer sırasıyla
| # | İş | Neden | Ölçüt |
|---|---|---|---|
| 1 | Saha videosu işleyicisi | Kayıt gelince tek komutla sonuç | ADR 7 |
| 2 | Durağan manzaradan kayma ölçümü | 0,1° kaymayı uçaklar günde yaklaşık yarı yarıya yakalıyor | ADR 8 |
| 3 | Dedektörü yer kamerasında sınamak | Şimdiye kadar yalnız havadan görüntüde ölçüldü | ADR 9 |

Ertelenen: kullanıcı testi (insan gerekir), uzun gerçek dizi (açık veri yok), depo lisansı (karar kullanıcının).
