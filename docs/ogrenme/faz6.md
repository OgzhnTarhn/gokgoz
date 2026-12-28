# Faz 6: C++ motoru

## Ne yaptık
Kamera modeli, atama, izleyici ve tespit C++20 ile yeniden yazıldı. Python sürümü "doğru cevap" kabul edildi; ondan
üretilen örnekler C++ testlerine kondu. Böylece çeviri hatası sessizce geçemiyor.

## Fikirler
- **Altın veri:** girdiler ve Python çıktıları dosyada durur, C++ aynı sayıyı bulmak zorundadır.
- **ONNX:** eğitilmiş ağın dilden bağımsız dosyasıdır. ONNX Runtime onu C++ içinde çalıştırır.
- **p95:** karelerin %95'i bu süreden kısa sürer. Ortalama, ara sıra takılan bir sistemi iyi gösterir.
- **Süreyi doğru ölçmek:** ilk çağrı ısınmadır, sayılmaz. Makine başka iş yaparken alınan süre atılır.

## Mülakat soruları
1. Python ile C++ neden bit bit aynı değil? *Toplama sırası ve komut kümesi farklı. Kabul sınırı bu yüzden önceden yazıldı.*
2. `unique_ptr` ile Impl gizlemenin yararı? *ONNX Runtime başlıkları dışarı sızmaz, derleme kısalır.*
3. Süreyi en çok ne yiyor? *Evrişimler. Tam çözünürlük pahalı; hedef birkaç piksel olduğu için küçültmek de cismi siler.*
4. Sanitizer ne yakalar? *Sınır dışı erişim, serbest bırakılmış bellek, tanımsız davranış. Yarış durumunu yakalamaz, onun için TSan gerekir.*
5. Jetson'a nasıl taşırsın? *Aynı ONNX dosyası TensorRT ile. Taşınmadan süre söylenmez, yeniden ölçülür.*
