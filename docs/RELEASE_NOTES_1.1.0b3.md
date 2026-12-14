# COSA 1.1.0b3 — Ayrı sıcaklık/kombi olaylarının incelenmesi

HA'dan gelen gerçek tanılama, varsayılan raporun yaklaşık 24 saate yayılan, ayrı sıcaklık ve kombi olayları içerdiğini gösterdi. Bu gözlem 30/60/90 günlük tarih parametrelerini veya sürekli ısıtma aralığı semantiğini doğrulamaz.

Önceki temizlik filtresi `combiStateOn` ve `pairLost` boolean değerlerini gereğinden fazla gizliyordu. Bu sürüm gerçek boolean değerleri korur; kimlik ve bilinmeyen değerler gizli kalır.

## Ne eklendi?

- Bounded raporun tüm satırlarında alan/tür/sayı envanteri (`field_inventory`).
- İç sıcaklık, dış sıcaklık ve gerçek boolean kombi kaydı sayıları (`named_measurement_counts`). Bu alan adlarının yorumu hâlâ aday semantiktir; sayımlar eğitim yetkisi vermez.
- En fazla 256 satırlık küçük raporlarda kimlik bilgileri temizlenmiş kayıtların tamamı (`cleaned_rows`). Çıktı 24 KB sınırını aşarsa ayrıntılar çıkarılır ve `complete_rows_exported=false` gösterilir.
- Dış sıcaklık bulunup bulunmadığını ve sparse olay sürelerinin doğrulanmadığını açıkça gösteren değerlendirme.

## Kullanıcı adımı

1. HACS'tan `v1.1.0b3` ön sürümünü yükleyip HA'yı yeniden başlatın.
2. Mevcut yalnız öğrenme modu ve kayıtlar korunur.
3. COSA entegrasyonundan yeni tanılama dosyasını indirin. `data.reports_evidence` altında envanter ve temizlenmiş kayıtlar bulunur.

Bu aşama ilk geçmiş termal modelin oluştuğunu göstermez. Dış sıcaklık veya geçerli ısıtma süreleri yoksa rapor ortalamalarıyla bunlar tamamlanmaz. Bugünkü forecast geçmiş ölçüm yerine geçirilmez. Canlı öğrenme devam eder, otomatik kontrol kapalıdır.

## Validation / English

63 tests pass on both supported test environments. New cases use synthetic values with the observed field layout, not personal report fixtures. Tests verify sparse boolean preservation, outdoor fields present only in unsampled rows, bounded complete export and unchanged secret redaction. No extra Cosa requests, parameter probing or device writes were added.
