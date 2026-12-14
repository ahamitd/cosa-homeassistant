## 1.1.0b9 — Learning pilot

- Compare the model against unchanged temperature separately at 30 and 60 minutes. Keep evaluating unpublished candidates so forecasts can recover.
- Show observed comfort coverage, localized decisions and the current forecast source. Suppress unverified timing suggestions.
- Avoid training on earlier device settings after restart. Treat profile, mode and target changes as scenario changes.
- [Türkçe katılım ve geri bildirim rehberi](docs/RELEASE_NOTES_1.1.0b9.md)

## 1.1.0b8 — Comfort and heating request

- Pair measured time in the target band with request minutes on the same observed intervals. Retain 24 hours of aggregates across restart.
- Filter infeasible plans before comparing runtime. Validate the model before suggesting early stops at a setback.
- Add a local response-only beta summary and restore blank 15/120 minute forecast names. Preserve custom labels and user disables.

## 1.1.0b7 — Local regulation preview

- Compare PID and hysteresis, track fallback and candidate errors separately, and observe timer readbacks. See the b7 release notes.

## 1.1.0b6 — 2026-12-12 — visible sensors and durable prospective validation

- Enable every adaptive sensor by default; upgrade integration-disabled adaptive sensors while preserving user disables and legacy IDs/preferences.
- Persist up to 400 completed prospective outcomes for seven days, with strict numerical validation and model-family isolation. Discard pending forecasts across restart or gaps.
- Show sample counts, MAE, signed bias, empirical P90, persistence baseline and scenario coverage. Report changed-request forecast errors while excluding them from conditional readiness. Persistence fallback cannot satisfy model readiness.
- Round published numerical sensor values to avoid insignificant per-poll recorder changes. No new Cosa requests or automatic device writes.
- 92 tests pass on both supported HA/Python matrix rows, including registry migration, corruption isolation, restart, gap and prospective-scenario regressions.

## 1.1.0b5 — 2026-12-12 — bounded initial rate model

- Solve the coupled box-constrained ridge problem explicitly instead of discarding every unconstrained fit with negative heat loss. Never flip coefficient signs.
- Label a zero-loss boundary solution as an initial rate baseline; suppress an unidentified heat-loss value and keep it permanently ineligible for model readiness.
- On the owner's observed report, retrospective 30-minute error improves slightly while 60-minute error does not. Rate-baseline horizons that fail their persistence benchmark use explicitly labeled persistence; 120-minute rate forecasts always use persistence.
- Initialize inertia from observed request windows. A rate baseline does not produce weather-aware preheat/MPC plans or nonzero ETA claims.
- Add a visible model-type entity and forecast basis attributes. Preserve existing samples and thermostat settings. Automatic writes remain structurally unavailable.

## 1.1.0b4 — 2026-12-12 — provisional report bootstrap

- Recognize the actually observed `outsideTemperature` field in both diagnostics and historical reconstruction; fix the earlier zero outdoor counter.
- Reconstruct bounded five-minute windows from raw time/temperature/outsideTemperature/targetTemperature/combiStateOn/pairLost events, retaining explicit uncertainty about persistence and historical configuration.
- Fit a provisional read-only initial RC model when sufficient physically plausible data exists. Prefer a current live-regime model once it can be fitted; never mark a report seed control-ready.
- Merge UTC windows with live priority and retention bounds, persist report windows without changing the existing window storage contract, and refresh the bootstrap at most every 30 minutes from already-fetched reports.
- Preserve reset/configuration cutoffs across restart. Exclude reconstructed windows from observed daily runtime and hysteresis episode metrics. Add report sample count and model-source diagnostics.
- No new API parameters, longer-period request claims, extra polling or automatic device writes.

## 1.1.0b3 — 2026-12-12 — sparse report evidence

- Preserve actual boolean `combiStateOn` and `pairLost` values in allowlisted diagnostics.
- Inspect the field inventory across the bounded report, including measurement counts, rather than inferring missing data from nine sampled rows.
- Export a small complete cleaned report (up to 256 rows, within the existing 24 KB cap) to inspect interleaved temperature/boiler events.
- Keep sparse-event continuity, historical calibration and RC training unverified; no guessed outdoor history, duration or range parameters.

## 1.1.0b2 — 2026-12-12 — report schema inspection

- Added bounded, allowlisted report evidence to HA diagnostics from the existing coordinator response; no extra API calls or control commands.
- Reports row structure, named timestamp candidate coverage and a small redacted sample. Unknown values and identifiers remain redacted.
- Removed the unverified claim that the default report is necessarily the last 24 hours.
- Historical training remains blocked until actual report field/time/heat semantics are verified. Existing live learning and stored samples are preserved.

## 1.1.0b1 — 2026-12-12 — read-only shadow beta

- Added opt-in local thermal learning, hourly Cosa forecast simulation, conditional ETA and local comfort-plan suggestions.
- Added read-only hysteresis recommendations, MPC preview, confirmed HA profile habit analysis, TR/EN options/entities and bounded per-device storage.
- Automatic control remains unavailable pending physical capability/rollback validation; this prerelease does not enable active control.
- Preserved legacy IDs, presets, service payloads and HA 2024.1 minimum; fixed zero hysteresis preservation and climate feature compatibility.
- Added synthetic API, model, safety, storage and lifecycle tests, two-version CI and checked release packaging.

Türkçe: Varsayılan kapalı öğrenme ve öneri motoru eklendi. Cihaz doğrulaması bekleyen aktif kontrol kapalıdır; kararlı yayın yapılmadı.

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.6] - 2026-10-11

### Added
- **Kombi Çalışma ve Durma Toleransı (PID Aralığı / Histerezis) Kontrolleri**
  - `number.cosa_combi_work_range` (`pidWindowLow`): Hedef sıcaklığın kaç derece altına inildiğinde kombinin devreye gireceği ayarı (0.0°C - 2.0°C, varsayılan 0.1°C).
  - `number.cosa_combi_stop_range` (`pidWindowHigh`): Hedef sıcaklığın kaç derece üstüne çıkıldığında kombinin devreden çıkacağı ayarı (0.0°C - 2.0°C, varsayılan 0.2°C).
  - `cosa.set_combi_range` servisi: Otomasyonlar ve scriptler üzerinden kombi çalışma ve durma toleranslarını dinamik olarak ayarlama desteği.
- **Açık Pencere Kapalı Kalma Süresi (`number.cosa_open_window_duration`)**:
  - Cosa bulut API'sindeki `openWindowDuration` parametresi entegre edildi.
  - 15 ile 90 dakika arasında 15 dakikalık adımlarla hareket eden number varlığı eklendi.
- **Süreli Mod Süresi Özniteliği (`timer_duration`)**:
  - Termostat (`climate`) entity'sine `timer_duration` extra state attribute'u eklendi; aktif Turbo veya Havalandırma süresini kartlar ve otomasyonlar için anlık takip edebilme imkanı sağlandı.
- **Yeni Servisler**:
  - `cosa.set_schedule`: Cosa termostatı doğrudan haftalık program/takvim moduna geçirme servisi.
  - `cosa.set_auto`: Cosa termostatı doğrudan akıllı otomatik plana geçirme servisi.
- **Home Assistant Kurumsal Varlık Kategorizasyonu & Otomatik Migrasyon**:
  - Histerezis, kalibrasyon, açık pencere algılama ve süre ayarları `EntityCategory.CONFIG` (Yapılandırma) kategorisine alındı.
  - Pil, voltaj, sinyal gücü, ağ kalitesi ve bağlantı sensörleri `EntityCategory.DIAGNOSTIC` (Tanılama) kategorisine ayrıldı.
  - Mevcut kurulu sistemler için `async_setup_entry` içine otomatik kayıt defteri migrasyon motoru eklendi.
- **Kapsamlı Türkçe Lokalizasyon (`translations/tr.json`)**:
  - Tüm servisler, sensörler, anahtarlar ve sayısal varlıklar için standart Home Assistant Türkçe çeviri dosyası eklendi.

### Fixed
- **Preset Sıcaklık İzolasyonu**:
  - Termostat arayüzünden manuel hedef sıcaklık değiştirildiğinde kayıtlı Evdeyim (`homeTemperature`), Dışarıdayım (`awayTemperature`) veya Uyku (`sleepTemperature`) preset değerlerinin ezilmesi engellendi; değişiklikler güvenle anlık özel sıcaklık (`customTemperature`) ve manuel moda yönlendirildi.
- **Sıcaklık Kalibrasyonu Tip Uyumu**:
  - API JSON yanıtında metin (str) olarak dönebilen `calibration` değerleri için güvenli `float()` dönüşümü eklendi; coordinator listener çökmesi engellendi.
- API `set_combi_settings` çağrısında sunucu tarafından reddedilen parametreler temizlendi ve stabilite sağlandı.

## [1.0.2] - 2025-12-02

### Fixed
- Rapor sensörleri artık doğru veriyi gösteriyor (API response yapısı düzeltildi)
- Dış sıcaklık, dış nem ve hava durumu sensörleri düzeltildi
- get_forecast ve get_reports API metodları düzeltildi

## [1.0.1] - 2025-12-02

### Added
- **Rapor Sensörleri (Son 24 Saat İstatistikleri)**
  - Toplam Çalışma Süresi (saat)
  - Evde Modu Çalışma Süresi
  - Uyku Modu Çalışma Süresi
  - Ortalama Sıcaklık
  - Maksimum/Minimum Sıcaklık
  - Maksimum/Minimum Nem
  - Dış Ortam Ortalama Sıcaklık
  - Ağ Kalitesi
- **Çocuk Kilidi Switch** - Çocuk kilidi özelliğini açıp kapama
- **Açık Pencere Algılama Switch** - Açık pencere algılama özelliğini açıp kapama
- **Kalibrasyon Number** - Sıcaklık kalibrasyonu (-5°C ile +5°C arası)
- **Preset Sıcaklık Kontrolleri** - Evde, Dışarı, Uyku ve Manuel sıcaklıkları ayarlama
- HACS ve Hassfest GitHub Actions eklendi

### Improved
- Optimistik güncellemeler ile daha hızlı UI yanıtı
- HVAC ve preset mod değişikliklerinde anlık görsel güncelleme
- API isteklerinde daha iyi hata yönetimi

## [1.0.0] - 2024-01-01

### Added
- Initial release of COSA Home Assistant integration
- Support for COSA thermostat control
- Temperature control (5-32°C)
- Preset modes: Home, Away, Sleep, Custom
- HVAC mode control (Heat/Off)
- Humidity and temperature sensors
- Automatic updates every 10 seconds
- Config flow for easy setup
- Turkish language support for configuration
