# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.7] - 2026-11-28

### Fixed
- Oturum (token) süresi dolduğunda entegrasyon artık otomatik olarak yeniden giriş yapıp isteği tekrarlıyor; daha önce HA yeniden başlatılana kadar tüm istekler başarısız oluyordu.
- Açılışta internet veya Cosa API erişilemezse entegrasyon kalıcı olarak hata vermek yerine `ConfigEntryNotReady` ile tekrar deniyor.
- Şifre değiştiğinde veya giriş reddedildiğinde Home Assistant "yeniden kimlik doğrulama" (reauth) akışını başlatıyor; entegrasyonu silip yeniden eklemeye gerek yok.
- Yeniden giriş yalnızca token hatalarında (kod 102/104 veya HTTP 401/403) yapılıyor; hatalı şifre (111) reauth başlatıyor, sunucu hataları ise sadece tekrar deneniyor.
- Aynı cihaz iki kez eklenemiyor (unique_id = cihaz ID'si); mevcut kurulumlara otomatik ekleniyor.
- API zaman aşımı 60 sn'den 5 sn'ye indirildi.

### Changed
- Hava durumu tahmini 30 dakikada, rapor verisi saatte bir çekiliyor (önceden her 15 saniyede 3 istek atılıyordu). Termostat durumu 15 saniyede bir güncellenmeye devam ediyor.
- Tüm API çağrıları tek bir istek yardımcısından geçiyor; zaman aşımı ve bağlantı hataları `CosaAPIError` olarak yükseltiliyor.
- Dış nem sensörü artık yüzde olarak gösteriliyor (API 0-1 arası oran dönüyordu, 0.96 yerine 96).
- Minimum Home Assistant sürümü 2024.11.0.
- iOS uygulamasının User-Agent'ı yerine entegrasyonun kendi User-Agent'ı gönderiliyor (API ikisini de aynı şekilde kabul ediyor).

### Added
- `tests/` altında pytest-homeassistant-custom-component tabanlı testler.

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
