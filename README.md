# COSA Smart Thermostat - Home Assistant Entegrasyonu

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub release](https://img.shields.io/github/v/release/ahamitd/cosa-homeassistant)](https://github.com/ahamitd/cosa-homeassistant/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

<p>
  <img src="custom_components/cosa/icon.png" alt="COSA Logo" width="128">
</p>

COSA akıllı termostatınızı Home Assistant üzerinden izleyin ve yönetin.

**[v1.1.0b9 beta katılım rehberi](docs/RELEASE_NOTES_1.1.0b9.md)** · Adaptif öğrenme isteğe bağlıdır. Pilot sırasında yalnızca öğrenmeyi açın. Beta özeti otomatik gönderilmez.

---

## ✨ Özellikler

### 🌡️ Termostat Kontrolü
- Sıcaklık ayarlama (0.1°C hassasiyet)
- Anlık sıcaklık ve nem gösterimi
- Kombi açık/kapalı durumu

### 🏠 6 Preset Modu
| Mod | İkon | Açıklama |
|-----|------|----------|
| Evde | 🏠 | Ev modu sıcaklığı |
| Uyku | 🛏️ | Gece/uyku modu |
| Dışarı | 🚶 | Dışarıda modu |
| Manuel | ⚙️ | Manuel sıcaklık ayarı |
| Otomatik | 🤖 | Otomatik mod |
| Haftalık | 📅 | Haftalık program |

### 📊 Sensörler (20+ adet)
- Oda sıcaklığı ve nem
- Dış hava sıcaklığı ve nem
- Hava durumu (Türkçe: Güneşli, Bulutlu, Yağmurlu vb.)
- Pil seviyesi ve voltajı
- Sinyal gücü (RSSI)
- Kombi durumu
- Firmware versiyonu
- Ve daha fazlası...

### 🔒 Ek Özellikler
- Açık pencere algılama ve bekleme süresi ayarı
- Kombi çalışma ve durma histerezis toleransları
- Bağlantı durumu izleme
- 15 saniyede bir otomatik güncelleme

---

## 🚀 Servisler (Services)

Beta özeti yalnızca seçili kurulumun yerel istatistiklerini döndürür. Diğer Cosa servisleri birden çok kurulumda tüm yüklü Cosa cihazlarına komut gönderebilir.

| Servis | Açıklama | Parametreler |
|--------|----------|--------------|
| `cosa.beta_summary` | Gönüllü beta özeti | Birden fazla kurulumda `config_entry_id` |
| `cosa.set_turbo` | Süreli ısıtma başlatır. Hedef sıcaklık parametresi yoktur. | `duration` (arayüzde 5–180 dk) |
| `cosa.set_ventilation` | Belirlenen süre boyunca havalandırma modunu etkinleştirir | `duration` (arayüzde 5–180 dk) |
| `cosa.cancel_timer` | Aktif süreli modu iptal eder ve önceki çalışma moduna döner | - |
| `cosa.set_combi_range` | Kombinin çalışma ve durma histerezis eşiklerini ayarlar | `work_range` (0.0-2.0°C), `stop_range` (0.0-2.0°C) |
| `cosa.set_schedule` | Termostatı haftalık program/takvim moduna geçirir | - |
| `cosa.set_auto` | Termostatı akıllı otomatik moda geçirir | - |

---

## 📦 Kurulum

### Yöntem 1: HACS ile Kurulum (Önerilen)

1. **HACS'ı açın** → Entegrasyonlar sekmesine gidin

2. **Özel depo ekleyin:**
   - Sağ üst köşedeki **⋮** (üç nokta) menüsüne tıklayın
   - **"Özel depolar"** seçin
   - Depo URL'si: `https://github.com/ahamitd/cosa-homeassistant`
   - Kategori: **Entegrasyon** seçin
   - **Ekle** butonuna tıklayın

3. **Entegrasyonu kurun:**
   - HACS'ta **"COSA Smart Thermostat"** arayın
   - **İndir** butonuna tıklayın
   - İndirme tamamlandığında **Home Assistant'ı yeniden başlatın**

4. **Entegrasyonu ekleyin:**
   - **Ayarlar** → **Cihazlar ve Hizmetler** → **+ Entegrasyon Ekle**
   - **"COSA"** arayın ve seçin
   - COSA hesap bilgilerinizi girin

### Yöntem 2: Manuel Kurulum

1. Bu depoyu indirin veya klonlayın:
   ```bash
   git clone https://github.com/ahamitd/cosa-homeassistant.git
   ```

2. `custom_components/cosa` klasörünü Home Assistant'ın `config/custom_components/` dizinine kopyalayın:
   ```
   config/
   └── custom_components/
       └── cosa/
           ├── __init__.py
           ├── api.py
           ├── binary_sensor.py
           ├── climate.py
           ├── config_flow.py
           ├── const.py
           ├── manifest.json
           ├── number.py
           ├── sensor.py
           ├── services.yaml
           ├── strings.json
           ├── switch.py
           └── translations/
               └── tr.json
   ```

3. Home Assistant'ı yeniden başlatın

4. **Ayarlar** → **Cihazlar ve Hizmetler** → **+ Entegrasyon Ekle** → "COSA" arayın

---

## ⚙️ Yapılandırma

### Giriş Bilgileri

Entegrasyonu eklerken COSA mobil uygulamasında kullandığınız bilgileri girin:

| Alan | Açıklama |
|------|----------|
| **E-posta** | COSA hesabınızın e-posta adresi |
| **Şifre** | COSA hesabınızın şifresi |

### Cihaz Seçimi

Hesabınızda birden fazla cihaz varsa, kontrol etmek istediğiniz cihazı seçmeniz istenecektir.

---

## 🎛️ Entity'ler

### Climate (1 adet)
Ana termostat kontrolü - sıcaklık ayarlama, mod değiştirme (Evde, Uyku, Dışarı, Manuel, Otomatik, Haftalık), açma/kapama

### Sayısal Varlıklar / Number (8 adet - Yapılandırma)

| Varlık | Açıklama | Aralık |
|--------|----------|--------|
| Evde Hedef Sıcaklığı | Ev modu hedef sıcaklığı | 15.0 - 28.0 °C |
| Uyku Hedef Sıcaklığı | Uyku modu hedef sıcaklığı | 15.0 - 28.0 °C |
| Dışarı Hedef Sıcaklığı | Dışarı modu hedef sıcaklığı | 5.0 - 25.0 °C |
| Manuel Hedef Sıcaklığı | Manuel mod hedef sıcaklığı | 5.0 - 35.0 °C |
| Kombi Çalışma Toleransı | Hedef sıcaklığın altına inildiğinde kombinin devreye girme eşiği | 0.0 - 2.0 °C |
| Kombi Durma Toleransı | Hedef sıcaklığın üstüne çıkıldığında kombinin devreden çıkma eşiği | 0.0 - 2.0 °C |
| Sıcaklık Kalibrasyonu | Cihaz sıcaklık ölçüm sapma düzeltmesi | -5.0 - +5.0 °C |
| Açık Pencere Süresi | Havalandırma algılandığında bekleme süresi | 15 - 90 dk |

### Switch (1 adet - Yapılandırma)

| Switch | Açıklama |
|--------|----------|
| Açık Pencere Algılama | Açık pencere korumasını aç/kapat |

*(Not: Çocuk kilidi donanım desteğine göre climate varlığının özniteliklerinde takip edilebilir)*

### Binary Sensörler (2 adet)

| Sensör | Açıklama | Kategori |
|--------|----------|----------|
| Isıtma | Kombi şu an aktif ısıtıyor mu? | - |
| Bağlantı | Cihaz bulut servisine bağlı mı? (`connectivity`) | Tanılama (Diagnostic) |

### Sensörler (20+ adet)

| Sensör | Açıklama | Birim | Kategori |
|--------|----------|-------|----------|
| Oda Sıcaklığı | Mevcut oda sıcaklığı | °C | - |
| Nem | Oda nem oranı | % | - |
| Hedef Sıcaklık | Ayarlanan hedef sıcaklık | °C | - |
| Pil Voltajı | Termostat pil voltajı | V | Tanılama |
| Pil Seviyesi | Pil yüzdesi | % | Tanılama |
| Sinyal Gücü | WiFi sinyal gücü | dBm | Tanılama |
| Kombi Durumu | Açık/Kapalı | - | - |
| Mod | Manuel/Otomatik/Haftalık | - | - |
| Seçenek | Evde/Uyku/Dışarı/Manuel | - | - |
| Dış Sıcaklık | Dış hava sıcaklığı | °C | - |
| Dış Nem | Dış hava nemi | % | - |
| Hava Durumu | Güneşli/Bulutlu/Yağmurlu vb. | - | - |
| Firmware | Cihaz yazılım versiyonu | - | Tanılama |

---

## 🔧 Sorun Giderme

### "Bağlantı Kurulamadı" Hatası
- İnternet bağlantınızı kontrol edin
- COSA uygulamasında giriş yapabildiğinizi doğrulayın
- VPN veya firewall ayarlarını kontrol edin

### "Geçersiz Kimlik Doğrulama" Hatası
- E-posta ve şifrenizin doğru olduğundan emin olun
- COSA mobil uygulamasında giriş yapabildiğinizi test edin

### Sıcaklık Güncellenmiyor
- Home Assistant'ı yeniden başlatın
- Entegrasyonu silip yeniden ekleyin
- Log dosyalarını kontrol edin

### Logo/İkon Görünmüyor
- Tarayıcı önbelleğini temizleyin (Ctrl+F5)
- Home Assistant'ı yeniden başlatın

### Güncelleme Aktif Olmadı
- Entegrasyonu **silip yeniden ekleyin**
- Veya Home Assistant'ı tamamen **yeniden başlatın**
- HACS'tan güncelleme yaptıysanız mutlaka restart gerekli

---

### Güncelleme Aralığı
Entegrasyon her **15 saniyede** bir COSA API'sinden veri çeker.

---

## 📄 Lisans

Bu proje MIT Lisansı altında lisanslanmıştır. Detaylar için [LICENSE](LICENSE) dosyasına bakın.

---

## ⚠️ Telif Hakkı ve İletişim

Bu entegrasyon **resmi olmayan** bir topluluk projesidir ve COSA/Nuvia tarafından desteklenmemektedir.

**Telif, ticari kullanım veya sorularınız için:**
- 📧 Telegram: [@ahamitd](https://t.me/ahamitd)
- 🐛 GitHub Issues: [https://github.com/ahamitd/cosa-homeassistant/issues](https://github.com/ahamitd/cosa-homeassistant/issues)

---

## 🤝 Katkıda Bulunma

Katkılarınızı bekliyoruz! Lütfen [CONTRIBUTING.md](CONTRIBUTING.md) dosyasını inceleyin.

---

## 🙏 Teşekkürler

- [Telegram Akıllı Evler Topluluğu](https://t.me/+hvkiQg0YIERiY2Fk)'na
- Home Assistant topluluğuna
- HACS ekibine
- Tüm katkıda bulunanlara

---

* **Geliştirici:** [@ahamitd](https://github.com/ahamitd)
* **Katkıda Bulunan:** [@bselcuk](https://github.com/bselcuk)

⭐ Bu projeyi beğendiyseniz yıldız vermeyi unutmayın!

## Adaptive heating — v1.1.0b9 shadow beta

[TR · Konfor, ısıtma talebi ve gönüllü beta özeti](docs/RELEASE_NOTES_1.1.0b8.md)

[TR · Ön ısıtma, erken durdurma, PID karşılaştırması ve doğrulama](docs/RELEASE_NOTES_1.1.0b7.md)

Adaptive heating is **off by default**. This branch adds local Cosa-only learning,
conditional forecasts/ETA, a user-approved local comfort plan, preheat suggestions,
hysteresis recommendations and MPC previews. It sends **zero automatic Cosa writes**.
Active control requires firmware/rollback verification and is unavailable here.

In the COSA integration options select `learning`, then enable only the desired
suggestions. No new sensor, weather provider, API key or learning server is needed.
An example local plan (0=Monday) is:

```text
0 07:00 home
0 23:00 sleep
1 07:00 home
1 23:00 sleep
```

Times use HA's configured timezone. Profiles are `home`, `sleep`, `away`, `custom`.
Saving this plan approves a local preview; it does not write Cosa's weekly program.
Forecasts assume the current heating request continues; ETA assumes continuous heat.
Unknown data produces unknown results. Heat-request hours are not gas/kWh savings.

Türkçe: Adaptif ısıtma varsayılan kapalıdır. Entegrasyon seçeneklerinden `learning`
ile yalnız öğrenme açılır; ön ısıtma, histerezis ve erken kapatma çıktıları öneridir.
Cihaz üzerinde doğrulanmış güvenli geçici hedef ve geri dönüş mekanizması olmadan
aktif kontrol açılmaz. Yerel plan Cosa haftalık programını değiştirmez. Modeli silmek
isterseniz seçeneklerden tek kullanımlık silme iznini açıp model silme düğmesine basın.
Mevcut sensörler, preset'ler, servisler ve açık pencere koruması korunur.

See [implementation status and device validation](docs/ADAPTIVE_HEATING_STATUS.md)
and [the full development specification](docs/ADAPTIVE_HEATING.md). Existing Recorder
states and report summaries are not silently accepted as trusted thermal training.
This is an opt-in prerelease for testing through Home Assistant; stable release and active control remain separate.


### Historical report bootstrap (1.1.0b4)

While learning is enabled, the engine now reads the already-fetched sparse Cosa
report and recognizes its observed `outsideTemperature` field. It reconstructs
bounded five-minute training windows from actual room/weather/target and boiler
events. Unknown gaps, conflicts, lost pairing and target changes are rejected.

When enough physically plausible data exists, a report model can seed read-only
predictions immediately. Diagnostics identify it as `cosa_report_provisional`;
it is never control-ready. Historical calibration and event continuity remain
uncertain. Retrospective fit errors on interpolated report windows do not prove
prospective accuracy. A current live-regime model takes priority when available.

Live and reconstructed windows share a bounded local store, with live measurements
winning UTC overlaps. Their unknown regimes are fitted separately. Reports are
re-examined at most every 30 minutes, without any extra Cosa request. The default
report currently observed covers about 24 hours; 30/60/90 day API parameters remain
unverified. Retention settings govern local accumulation, not cloud query periods.

The history sample sensor counts derived windows, not independent raw measurements.
Resetting the model or changing known configuration prevents an old report from
re-seeding the model across that cutoff. If the report is inadequate, live learning
continues. No average, total runtime or current forecast replaces missing past data.


### Initial rate model (1.1.0b5)

The fitter now solves bounded ridge least squares with coupled coefficients. If
heat loss lies on the zero boundary, the result is explicitly an **initial rate
model**, not an identified RC house model. Its heat-loss sensor remains unknown,
readiness stays false, and weather-aware preheat/MPC plans remain unavailable.
A rate-baseline forecast uses persistence at horizons where its retrospective
error does not beat persistence; forecast attributes disclose the basis. A
15-minute rate forecast is unvalidated separately, and the 120-minute fallback
is always persistence. No calibrated prediction intervals are claimed.

The house-specific retrospective result is not a prospective accuracy guarantee.
Model type, source and per-horizon basis are visible in HA. Existing live samples
and ordinary Cosa control remain unchanged. No automatic device writes are enabled.


### Ready-to-view sensors and durable validation (1.1.0b6)

All adaptive sensors are enabled by default. New installations do not require
individually enabling forecasts, model quality or sample counters. Upgrades also
enable adaptive sensors previously disabled by the integration; deliberate user
disables and legacy sensor preferences are preserved. Learning itself still starts
off and reads coordinator data independently of entity visibility or Recorder.

Completed 30/60-minute prospective outcomes survive restart for up to seven days
and 400 records per thermostat. Pending predictions are discarded on restart;
missing measurements or connection gaps are never filled in as validation data.
Historical report holdout and independent future observations remain separate.

MAE sensors report all valid published forecasts, including those where the
heating-request scenario changed. Their attributes show signed bias (prediction
minus observation), empirical 90th-percentile absolute error, persistence MAE,
scenario-matched count and last observation time. Separate count sensors make an
unknown error with zero samples understandable. Only scenario-matched model
predictions contribute to readiness; persistence fallback does not certify a model.
Records from different regimes, model kinds or live/report sources do not mix.
Outcomes include the coefficients used at issue time. Forecast origins are five
minutes apart and their horizons overlap; counts are not independent experiments.

Türkçe: Adaptif sensörler artık varsayılan etkindir. Motor sensörlerden değil Cosa
coordinator verisinden öğrenir. Yalnız öğrenmeyi bir kez seçmek yeterlidir. İleri
hata ve örnek sayıları yeniden başlatmada korunur; henüz gerçekleşmemiş tahminler
ve bağlantı boşlukları doğrulama sonucu sayılmaz. İlk hız modeli ve doğrulanmamış
cihaz yetenekleri aktif kontrole izin vermez.
