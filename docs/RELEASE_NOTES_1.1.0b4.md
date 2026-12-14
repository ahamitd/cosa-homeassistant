# COSA 1.1.0b4 — Geçmiş raporlarından geçici başlangıç modeli

Gerçek HA tanılamasında dış hava alanının `outsideTemperature` olduğu doğrulandı. Önceki sayaç ve temizlik filtresi bu adı tanımadığı için dış sıcaklığı hatalı şekilde sıfır gösteriyordu. Düzeltildi.

## Yeni davranış

Yalnız öğrenme açıkken motor, HA'nın zaten aldığı rapordaki ham `time`, `temperature`, `outsideTemperature`, `targetTemperature`, `combiStateOn` ve `pairLost` kayıtlarından eğitim pencereleri oluşturmayı dener. Özetler ve günlük ortalamalar kullanılmaz. Ek Cosa sorgusu yapılmaz.

- Oda sıcaklığı için en fazla 31 dakika, hava için 90 dakika komşu kayıt aralığıyla interpolasyon; bunlar bağımsız ham ölçüm sayılmaz.
- Kombi için yalnız geçerli iki uç kayıt arasında, en fazla 6 saat ve gözlenen bir saniyelik eski/yeni durum çiftleriyle koşullu süre hesabı. Bu, olayların eksiksizliğinin veya fiziksel alevin kanıtı değildir.
- Kayıp eşleşme, bilinmeyen durum, eksik hedef, hedef değişimi, çatışan kayıt, veri boşluğu ve aşırı sıcaklık eğimi dışlanır.
- Yeterli ve fiziksel olarak makul veri varsa geçici RC başlangıç modeli hesaplanır. `model_source=cosa_report_provisional`, modelin `ready` alanı daima false kalır. Geçici fit için son 48 saatin rapor pencereleri kullanılır. Sayısal model üretilemiyorsa neden görünür ve canlı öğrenme sürer.
- Canlı kayıtlar tarihsel kayıtlarla UTC bazında birleştirilir; çakışmada canlı kazanır. Bilinmeyen geçmiş konfigürasyonu mevcut canlı rejimle körlemesine havuzlanmaz. Yeterli canlı veriyle model kurulabildiğinde canlı model öncelik alır.
- Rapor en fazla 30 dakikada bir yeniden işlenir. Yerel 30/60/90 gün saklama, aynı dönemin Cosa API'den istenebildiği anlamına gelmez; tarih parametreleri hâlâ doğrulanmadı.
- Reset ve bilinen konfigürasyon değişiklikleri eski rapordan tekrar model kurulmasını bir zaman sınırıyla engeller. Mevcut canlı örnekler yükseltmede korunur.

## HA'da kontrol

1. HACS → COSA → Yeniden indir → `v1.1.0b4`, ardından HA yeniden başlatma.
2. Yalnız öğrenme açık kalsın. Rapor analizi executor'da arka planda yapılır.
3. Tanılamada `history.imported_windows`, `history.seed_fit`, `model_source`, `model` ve `metrics.adaptive_history_samples` alanlarına bakın.
4. Beklenen kaynak yeterli raporda `cosa_report_provisional`; yetersiz/uyumsuz veride model null olabilir ve canlı örnek sayısı artmaya devam eder.

Bu beta cihazınıza ait modelin gerçekten oluştuğunu önceden garanti etmez. Yeni tanılama ile doğrulanmalıdır. Geçmiş rapor üzerindeki uyum hatası gerçek ileri tahmin doğruluğu değildir; prospektif ölçümler ayrı birikir. Aktif kontrol, turbo, hedef veya ayar yazımı yoktur.

## Tests

74 tests pass on HA 2024.1.0/Python 3.12 and HA 2025.12.0/Python 3.13. Synthetic sparse reports exercise an initial fit, bounded interpolation, pairing/gaps, UTC dedup, live priority, no summary substitution and restart/reset isolation. No personal raw report fixture is committed. Real home model accuracy, missed events and longer Cosa request periods remain unverified.
