# COSA 1.1.0b1 — Home Assistant öğrenme ve öneri betası

Bu ön sürüm Home Assistant üzerinde yeni adaptif sistemi denemek içindir. Özellik varsayılan kapalıdır. Otomatik cihaz komutu göndermez; mevcut Cosa termostat kontrolünüz çalışmaya devam eder.

## Kurulum

1. HACS içinde COSA deposunu açın ve mevcutsa ön sürümleri/beta sürümleri göster seçeneğini etkinleştirin.
2. Sürüm seçimi veya yeniden indir ekranından `v1.1.0b1` sürümünü seçip indirin.
3. Home Assistant'ı yeniden başlatın.
4. Ayarlar → Cihazlar ve hizmetler → COSA → Yapılandır/Seçenekler ekranını açın. `adaptive_mode` için `learning` / Yalnız öğrenme seçin.
5. COSA cihazındaki Adaptif öğrenme durumu ve Geçerli termal örnekler sensörlerini kontrol edin. Ek tanılama sensörleri varsayılan devre dışı olabilir; cihaz varlıkları listesinden etkinleştirilebilir.

HACS arayüz etiketleri sürüme göre değişebilir. Ön sürüm listede görünmezse depo bilgilerini yenileyin. Paket alternatifi: release'teki `cosa.zip` içeriğini mevcut `config/custom_components/cosa/` klasörüne çıkarıp HA'yı yeniden başlatın. ZIP doğrudan entegrasyon dosyalarını içerir; fazladan `cosa/cosa/` katmanı oluşturmayın.

## Neyi deniyoruz?

- Mevcut Cosa coordinator verileriyle canlı termal öğrenme ve sınırlı yerel depolama.
- Saatlik Cosa hava tahmini şeması tanınabildiğinde koşullu sıcaklık ve hedefe varış tahminleri.
- İsteğe bağlı yerel konfor planı ve salt okunur ön ısıtma/histerezis/MPC önerileri.
- Yeniden başlatma, çok cihaz yalıtımı, tanılama ve yalnız adaptif model sıfırlama.

Başlangıçta `collecting` / Veri toplanıyor beklenir. Modelin oluşması yeterli güvenilir ısınma/soğuma verisine bağlıdır. Eksik veri halinde sayısal tahmin yerine bilinmiyor görülebilir.

## Bilinen sınırlar

- 30/60/90 günlük Cosa rapor parametreleri ve `report.data` satır şeması henüz doğrulanmadı. Bu sürüm geçmiş raporlarından otomatik ilk model eğitimi yapmaz. Rapor özetlerini veya günlük ortalamaları ham veri saymaz.
- Gerçek cihazda hedef sınırlı geçici komut ve bağımsız rollback doğrulanmadığı için aktif kontrol seçilemez.
- Fiziksel termostat, kurulu HACS yükseltme ve evinize özgü tahmin doğruluğu bu beta ile gözlenecek; henüz doğrulanmış sonuç değildir.
- Tasarruf yüzdesi, kWh veya yakıt tüketimi iddiası yoktur.

Sorun halinde `adaptive_mode=off` seçin. Gerekirse HACS üzerinden önceki `v1.0.6.1` sürümünü yükleyip yeniden başlatın. Model sıfırlama yalnız yerel adaptif veriyi siler; Recorder veya termostat ayarlarını silmez.

## Validation / English

Read-only shadow beta, disabled by default. 51 tests pass on HA 2024.1.0 / Python 3.12 and HA 2025.12.0 / Python 3.13. Lint, import and runtime ZIP checks pass. Adaptive coverage is 89%. Cosa HTTP tests use synthetic sessions. Historical report bootstrap and active device control are not implemented/verified in this beta. Existing stable users are not automatically migrated into learning mode.
