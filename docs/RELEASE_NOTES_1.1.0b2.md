# COSA 1.1.0b2 — Geçmiş rapor şeması tanılaması

Bu beta, HA'nın Cosa'dan zaten aldığı raporların gerçek yapısını incelemek için hazırlanmıştır. Canlı öğrenme devam eder; model/örnek verileri sıfırlanmaz. Otomatik cihaz kontrolü kapalıdır.

## Kurulum ve bir sonraki adım

1. HACS → COSA → Yeniden indir ekranından ön sürüm `v1.1.0b2` seçin.
2. Home Assistant'ı yeniden başlatın. Mevcut `learning` seçimi korunur.
3. COSA entegrasyonu başarıyla güncellendikten sonra üç nokta menüsünden **Tanılamayı indir** seçin.
4. Yeni JSON içindeki `data.reports_evidence` bölümünü inceleyin/paylaşın.

Bu bölüm rapor satırlarının alan adları ve türlerini, adlandırılmış zaman damgası adaylarının kapsadığı dönemi, birkaç sıcaklık/hedef/ısıtma/mod örneğini içerir. Bilinmeyen alan değerleri, hesap/cihaz kimlikleri ve konum değerleri aktarılmaz. Şeması bilinmeyen dizisel sayısal veriler tahmin yoluyla sıcaklık veya ısıtma durumuna dönüştürülmez.

## Sınırlar

- 30/60/90 gün için API parametreleri henüz doğrulanmadı; yeni tarih parametresi veya endpoint eklenmedi.
- Örneklerin mevcut zaman kapsamı, API'nin o dönemi istemeyi desteklediğini kanıtlamaz.
- Bu güncelleme geçmiş veriden model eğitiminin tamamlandığı anlamına gelmez. Gerçek satır şeması ve ölçüm semantiği doğrulandıktan sonra eğitim adaptörü eklenecek.
- Günlük ortalama ve toplam çalışma süresi ham ölçüm yerine kullanılmaz.
- Ek Cosa okuma isteği veya yazma/kontrol komutu yapılmaz. Tanılama mevcut coordinator yanıtını executor'da inceler.

## Validation / English

60 tests pass on HA 2024.1.0 and HA 2025.12.0. Schema examples in tests are synthetic and do not certify a Cosa API contract. Tests cover secret/identifier/location redaction, nonfinite input, unknown positional data, timestamp range inspection, bounded output and diagnostics with zero network calls/zero new collection. Lint, syntax and release ZIP checks pass.
