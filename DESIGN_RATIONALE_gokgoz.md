# GÖKGÖZ operatör ekranı: tasarım gerekçesi

2026-12-28. Tek ekran, Türkçe, Next.js statik çıktı. Kod: `ui/`.

**Özet.** Ekran üç işi destekler: bilinmeyen cismi bulmak, kamera yönüne güvenilip güvenilmeyeceğini anlamak, bir olaya
dönmek. Radar görünümü yerine kameranın gördüğü alan çizilir.

**Summary.** A single screen for three jobs: find an unknown object, judge whether the camera pointing can be trusted, and
jump back to an event. It draws what the camera sees instead of imitating a radar scope.

## 1. Kullanıcı ve görevler

Kullanıcı (varsayım, gerçek kişiyle doğrulanmadı): saatlerce ekrana bakan, matematikle değil kararla ilgilenen operatör.

| Görev | Yol | Ölçüt |
|---|---|---|
| G1 Bilinmeyeni bul, nedenini gör, işaretle | `B`, oku, `Tab`, `Enter` | 3 tuş |
| G2 Kamera yönüne güvenilir mi | Sağ üstteki panel | 0 etkileşim |
| G3 Olaya dön ve oynat | Olay satırı, `O` | 2 etkileşim |

## 2. Yerleşim

```text
+------------------------------------+-----------------+
| Gökgöz   benzetim notu    [düğmeler]                  |
+------------------------------------+-----------------+
| gökyüzü: açı ızgarası, cisimler    | Kamera yönü     |
|                                    | Seçili cisim    |
| uçuş yayları + zaman çubuğu        | Görünen cisimler|
| saat [Oynat] [Hız]   [Sonraki ...] | Olaylar         |
+------------------------------------+-----------------+
```

Dar ekranda aynı sıra tek sütuna iner.

## 3. Kararlar

| Karar | Neden | İlke | Yer |
|---|---|---|---|
| Koyu radar yerine gündüz göğü | Kamera gündüz çalışır; açı ızgarası gerçek kalibrasyondan çizilir | Gerçek dünyayla uyum | `components/Gok.tsx` |
| Zaman çubuğunun üstünde bütün oturumun uçuş yayları | Kesinti ve kayma bir bakışta görünür | Tanıma, hatırlama değil | `components/Serit.tsx` |
| Durum renk + biçim + yazı ile | Yalnız renk, renk körlüğünde kaybolur | WCAG 1.4.1 | `components/Simge.tsx` |
| Kamera kaymışken "bilinmeyen" yerine "doğrulanamıyor" | Yanlış yönle yapılan karşılaştırma suçlama üretmemeli | Hata önleme | `src/gokgoz/identify.py` |
| Kamera denetlenmediyse gerekçe "temkinli yorumlayın" der | Sistem bilmediğini söylemeli | Sistem durumunun görünürlüğü | `lib/metin.ts` |
| Uzaklık "tek kamerayla ölçülemez" | Olmayan bilgi tahmin gibi gösterilmez | Dürüstlük | `app/page.tsx` |
| Tek harfli kısayollar kapatılabilir | Ses girişi kullananlarda yanlış tetiklenir | WCAG 2.1.4 | `app/page.tsx` |

## 4. Tasarım sistemi

Bütün değerler `ui/app/tokens.css` içinde. Yazı: Barlow ve Barlow Semi Condensed (OFL, projeyle birlikte sunulur).

Hesaplanan kontrastlar (WCAG 2.1 formülü):

| Çift | Açık | Koyu | Eşik |
|---|---|---|---|
| metin / zemin | 13,3 | 13,8 | 4,5 |
| ikincil metin / zemin | 6,0 | 8,8 | 4,5 |
| ana düğme yazısı | 9,9 | 10,5 | 4,5 |
| kenarlık / zemin | 3,3 | 5,2 | 3 |
| tanınan / zemin | 6,2 | 9,2 | 3 |
| bilinmeyen / zemin | 6,2 | 8,1 | 3 |
| belirsiz / zemin | 6,0 | 9,5 | 3 |
| gökyüzü yazısı, en kötü uç | 8,3 | 6,8 | 4,5 |

## 5. Denetim

Tarayıcıda 320, 390, 768 ve 1280 piksel genişlikte, açık ve koyu temada koşuldu. axe-core 4.14.1: ihlal yok (hedef WCAG
2.2 AA). Yatay kaydırma, dokunma hedefi, metin aralığı, yüksek kontrast ve sağdan sola denetimleri geçti. G1 ve G3
klavyeyle tarayıcıda baştan sona denendi.

## Bilinen boşluklar

- Denetim aracının odak sırası kontrolü (E7) uyarı veriyor: odak sol sütunun altındaki düğmeden sağ sütunun üstüne
  geçiyor. İki sütunlu düzende okuma sırası budur, düzeltilmedi (önem 1).
- Gerçek kullanıcıyla test yapılmadı.
- Ekran okuyucuyla (NVDA) elle deneme yapılmadı.
- Gerçek görüntü yerine açı ızgarası var; saha kaydı gelince arka plana kare konabilir.
