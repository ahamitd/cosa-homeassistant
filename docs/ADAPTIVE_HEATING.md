# COSA Adaptive Heating — Codex uygulama şartnamesi ve yayın planı

**Proje:** [ahamitd/cosa-homeassistant](https://github.com/ahamitd/cosa-homeassistant)
**Hazırlanma:** 12 Aralık 2026
**İncelenen başlangıç:** `main`, commit `e5a5e130aa0067d67ee31a92134b2cc2c21e94da`, manifest sürümü `1.0.6.1`
**Hedef:** Mevcut HACS entegrasyonunun güvenli, geriye uyumlu, kendi kendine öğrenen yeni nesil ısıtma özelliği
**Önerilen ilk kararlı kapsam:** v1.1.0; sürümü yayın öncesi mevcut tag ve release geçmişine göre kesinleştir.

> **Codex için ana talimat:** Bu dosya ürün ve uygulama şartnamesidir. Projenin tüm kaynak kodlarını ve daha güncel commit'lerini önce incele. Sadece öneri veya örnek kod yazma: aşağıdaki aşamaları sırasıyla gerçek kod, otomatik testler, belgelendirme ve doğrulanabilir kabul kriterleriyle uygula. Her aşamanın sonuçlarını raporla; sonraki aşamaya geçmeden bağımlılıkları, başarısız testleri ve API belirsizliklerini çöz. Doğrulanamayan cihaz davranışını uydurma; ilgili kontrol özelliğini kapalı/öneri modunda tut. Canlı termostat testlerini ayrı, gönüllü ve kontrollü bir doğrulama aşaması olarak ele al. Doğrudan main'e yazma, mevcut release'i değiştirme veya kararlı release'i otomatik yayınlama. Yazma yetkisi varsa geliştirme dalına commit/push ve inceleme için PR hazırlanması; beta ve kararlı yayın ise aşağıdaki güvenlik kapıları ve proje sahibinin onayı ile yapılacaktır.

## 1. Ürün hedefi ve kapsam

Netatmo'nun belgelenen Auto-Adapt ve adaptif sıcaklık kontrolü prensiplerinden esinlenerek Cosa için özgün, yerel çalışan bir öğrenme motoru oluştur. Netatmo'nun kapalı kaynaklı algoritmasının birebir kopyası olduğu iddia edilmeyecek.

Başarı; hedef sıcaklığa zamanında varma, sıcaklık aşımının azalması, daha kararlı konfor, gereksiz ısıtma taleplerinin önlenmesi ve tekrarlanan Cosa kullanım tercihlerinin keşfidir. Gaz/elektrik tüketim ölçümü yoksa doğalgaz tasarrufu, kWh veya TL sonucu kesin olarak sunulmayacak.

### Değişmez ürün kararları

- **Sadece Cosa API verileri**: oda sıcaklığı, hedef, ısıtma talebi, modlar, cihaz ayarları, Cosa hava tahmini, Cosa geçmiş raporları ve bunların Home Assistant'ta saklanan geçmişi.
- Başka sıcaklık sensörü, Zigbee, hareket sensörü, telefon konumu, HA person/weather entity, Open-Meteo veya başka meteoroloji servisi kullanılmayacak.
- ChatGPT/LLM API, TensorFlow/PyTorch, harici öğrenme sunucusu, abonelik veya ayrı Home Assistant add-on gerekmeyecek. Bu bir HACS custom integration olarak kalacak.
- Tercihen Python standart kütüphanesi ve Home Assistant altyapısı; büyük bağımlılık yok. Yeni bağımlılık gerekiyorsa gerekçesi ve HA sürüm uyumu belgelenmeli.
- Kullanıcı başına ve termostat başına bağımsız model; hiçbir kişisel veri/telemetri merkezi sunucuya gönderilmez. Mevcut Cosa bulut haberleşmesi dışında yeni ağ servisi eklenmez.
- Yeni özellik varsayılan olarak **Kapalı**. Kapalı iken yeni API kontrol çağrısı, öğrenme kaydı veya davranış değişikliği olmamalı.
- Eski varlık unique ID'leri, cihaz registry kimlikleri, entity ID'leri, eski preset değerleri, servis isimleri, otomasyonlar ve cihaz güvenlik fonksiyonları korunmalı.
- İlk sürümde mevcut Cosa termostatı, röleye karar veren asıl kontrolcü olmaya devam eder. Yapay zekâ güvenli üst düzey planlama yapar; doğrudan röle PWM/PID sürmez.
- Soğutma, frozen/donma koruma, OFF, kullanıcı turbo/havalandırması veya veri belirsizliğinde aktif ısıtma müdahalesi yapılmaz.
- Otomatik kalibrasyon yapılmaz. Referans sensörü olmadan gerçek ölçüm hatası belirlenemez.
- Her özellik desteklenen firmware/model/API yeteneğine göre ayrı kapatılabilir; destek yoksa gerekçesi görünür olmalı.

## 2. Netatmo araştırması ve uyarlanacak ilkeler

| Netatmo'nun belgelenen davranışı | COSA tasarım kararı |
|---|---|
| Termal karakteristikleri normal kullanımda öğrenir; ilk aşamada histerezis | Önce gözlem modu, mevcut Cosa kontrolü korunur |
| Yaklaşık iki hafta öğrenme; kullanım ve veri çeşitliliğine bağlı | Gün sayısı değil, yeterli ısıtma/soğuma döngüsü ve doğrulama hatası belirleyici |
| Auto-Adapt ile program saatini hedefe ulaşma saati olarak değerlendirir | Cosa'nın gelecekteki güvenilir program geçişi üzerinden ön ısıtma |
| Dış sıcaklık ve meteoroloji verisini hesaba katar | Cosa'nın mevcut saatlik forecast dizisi ve iç sıcaklık ile zaman adımlı tahmin |
| Öğrenme başlamadan veya dış veri eksik olduğunda kimi sürümlerde 30 dk varsayılan tahmin | Aktif kontrol için daha güvenli tercih: veri yetersizse normal programa bırak, yalnızca isteğe bağlı bilgilendirici tahmin |
| Çoğu durumda 3 saat; özel düşük sıcaklıklarda daha uzun ön ısıtma | Cosa süreli komutlarının gerçek kısıtları; 3 saati aşan planı ancak güvenli mekanizma doğrulanırsa uygula |
| PID evin ataletiyle sıcaklık regülasyonu yapar; bazı cihazlarda daha sık döngü oluşturabilir | Cosa bulut komutları ile doğrudan PID/PWM taklit edilmez; histerezis önerisi ve güvenli üst seviye optimizasyon |
| Standart termostatta anketle haftalık program oluşturulabilir | Manuel davranış öğrenme bizim özgün modülümüz; otomatik program değişimi ayrı onayla |
| İnternet kesilince normal termostat işlevi sürer; adaptif tahmin devre dışı kalabilir | Cosa timer/rollback'in bağımsız çalışmasını gerçek cihazda doğrula; kesin olmadan aktif komut yok |

Netatmo'nun formülleri, iç model katsayıları, eğitim veri seti ve özel kaynak kodu açık değil. Aşağıda önerilen yöntemler bizim mühendislik tasarımımızdır. Netatmo'nun PID zamanları ve diğer marka ayarları Cosa'ya doğrudan kopyalanmamalı.

## 3. İncelenen GitHub kaynak kodu: gerçek mevcut altyapı

Depo salt-okunur olarak klonlanıp Python kaynakları, manifest, HACS metadata ve GitHub Actions dosyaları incelendi. Bu bölüm, yukarıdaki commit'in durumunu anlatır; Codex çalışırken HEAD'i yeniden doğrular.

| Dosya | Gerçek mevcut davranış / dikkat edilecek husus |
|---|---|
| `custom_components/cosa/__init__.py` | `async_setup_entry`, `DataUpdateCoordinator`, fiili 15 saniyelik polling. Dönen veri `{"endpoint": ..., "forecast": ..., "reports": ...}`. Cosa API istemcisi, token ve endpoint ID coordinator'a bağlanıyor. |
| `api.py` | `get_endpoint_detail`, `get_forecast`, `get_reports`, `set_mode`, `set_target_temperatures`, `set_combi_settings`, `set_device_settings`. Yeni öğrenme motoru var olan okuma sonuçlarını kullanabilir. |
| `climate.py` | İç sıcaklık `temperature`, aktif hedef profil `option` + profil sıcaklıkları. Türkçe preset değerleri. Optimistic UI değerleri var; bunlar öğrenme için gerçek ölçüm sayılmaz. |
| `binary_sensor.py` | Bağlantı `device.isConnected`; ısıtma `combiState == "on"`. Eksik alanlar AI tarafında OFF veya false kabul edilmeyecek. |
| `sensor.py` | Oda sıcaklığı/target, nem, mod, seçenek, Cosa dış sıcaklığı `forecast.hourly[0].temperature`, firmware, özet/rapor sensörleri. |
| `number.py` | Profil sıcaklıkları, kalibrasyon, çalışma/durma toleransı, açık pencere bekleme süresi. |
| `switch.py` | Açık pencere algılama ayarı. |
| `config_flow.py` | Hesap girişi ve endpoint seçimi; config entry sürümü 1. Mevcut options flow yok. |
| `const.py` | API endpoint tanımları ve limitler; 10 sn sabitleri olsa da gerçek polling `__init__.py` içinde 15 sn. |
| `services.yaml` | Turbo, havalandırma, iptal, kombi toleransı, schedule ve auto servisleri. |
| `strings.json`, `translations/tr.json`, `icons.json` | Lokalizasyon/ikon altyapısı; İngilizce ve Türkçe yeni entity/options çevirileri eklenecek. |
| `manifest.json`, `hacs.json` | Domain cosa; mevcut manifest 1.0.6.1, HACS minimum HA 2024.1.0, cloud_polling, aiohttp bağımlılığı. |

### 3.1 Cosa API alanları: veri sözleşmesi

| Alan | Kullanım | Durum |
|---|---|---|
| `endpoint.temperature` | İç ortam ölçümü, °C | Kaynakta doğrulandı |
| `endpoint.option`: home/sleep/away/custom/frozen | Aktif profil | Kaynakta doğrulandı |
| `endpoint.mode`: manual/auto/schedule/turbo/ventilation | Cosa modu | Kaynakta doğrulandı |
| `homeTemperature`, `sleepTemperature`, `awayTemperature`, `customTemperature`, `targetTemperature` | Profil ve efektif hedef | Kaynakta doğrulandı; tutarsızlık varsa güvenli engelleme |
| `endpoint.combiState` | On/off ısıtma talebi | Kaynakta doğrulandı; gerçek alev/gaz tüketimi olarak varsayma |
| `endpoint.device.isConnected` | Cihaz bağlantısı | Kaynakta doğrulandı |
| `endpoint.calibration` | Ölçüm konfigürasyonu değişikliği | Sayı veya string; değişim model segmenti açar |
| `endpoint.pidWindowLow/High` veya `endpoint.combiSettings.pidWindowLow/High` | Histerezis | İki konum kaynakta mevcut; çatışma ve 0.0 değerini doğru ele al |
| `openWindowEnable`, `openWindowDuration`, `openWindowState` | Havalandırma güvenliği | Alanlar var; gerçek state değerleri cihaz fixture'ı ile doğrulanmalı |
| `childLock`, `device.version`, `powerState` | Yeteneğe ve güvenliğe yardımcı | Yalnız doğrulanmış semantik |
| `rollbackAt`, `rollback` | Süreli mod geri dönüşü | Alanlar var; zaman birimi ve bağımsız timeout davranışı gerçek cihazda test edilmeli |
| `forecast.currently`, `forecast.hourly[]`, `forecast.daily[]` | Cosa hava durumu/tahmini | API istemcisi tüm cevabı döndürüyor; timestamp şeması/güncellik doğrulanmalı |
| `reports.data[]`, `reports.stats`, `reports.summary` | Geçmiş rapor | API yorumunda ve özet sensörlerinde var; data satırlarının formatı/ölçüm birimi doğrulanmalı |
| `reports.summary.runtimes` | Mevcut toplam/profil süre raporları | Bunların gerçek kombi ON süresi mi profil süresi mi olduğu kanıtlanmadan enerji hesabına katma |

**Önemli keşif:** `api.get_forecast(place_id, token)` zaten `/api/places/getForecast` üzerinden Cosa tahminini alıyor ve cevapta saatlik/daily veri dizileri bulunabileceği kodda belirtilmiş. Yeni dış hava servisine gerek yok. Ancak API'yi canlı hesapla sorgulayıp örnek veri görmeden timestamp alanlarını, saat kapsamasını, sıklığı veya birimlerini kesin kabul etme.

### 3.2 Kontrol API'si: bilinenler / sınırlar

- `set_mode(endpoint_id, mode, option=None, duration=None, rollback=None, token=None)`: `/api/endpoints/setMode` çağrısı. **Sıcaklık parametresi yok.** `async_set_turbo()` mevcut kodda tam kapasite ısıtma modudur; bir hedef sıcaklığa bağlı güvenli ön ısıtma olduğu varsayılmayacak. Mevcut UI süresi 5–180 dk, 5 dk adım.
- `set_target_temperatures()`: tüm dört profil sıcaklığını aynı payload içinde göndermektedir. Anlık bir sıcaklık ayarı değil; kayıtlı profilleri ezme ve eşzamanlı kullanıcı değişikliği riski var. AI varsayılan olarak profil sıcaklıklarını değiştirmez. Özellikle `custom` bile kalıcı ayar olabilir.
- `set_combi_settings()`: `combiSettings` gönderir, mevcut kod `cooling` ve `childLock` anahtarlarını filtreler ve eksikse `heating=True` ekler. Bu yan etkiler aktif ısıtma kontrolü açısından kritik; sadece doğrulanmış ısıtma konfigürasyonunda ve gerekli alanlar korunarak kullanılabilir.
- `pidWindowLow/High`: number UI 0–2°C, 0,1°C adım. Negatif stop toleransı desteklenmiş değil; asla uydurma.
- `calibration`: -5…+5°C, 0,1°C; okunur, AI otomatik yazmaz.
- `openWindowDuration`: 15–90 dk, 15 dk adım; AI yazmaz, mevcut fonksiyon korunur.
- Mevcut climate sınırları 5–32°C, 0,1°C adım; number profil adımı 0,5°C ve profil bazında farklı limitler olabilir. Kullanıcı izni, cihaz yeteneği ve en dar geçerli sınır uygulanmalı.
- `ENDPOINT_SET_SCHEDULE = "/api/endpoints/setSchedule"` sabiti var, fakat incelenen `api.py` **program okuma/yazma metodu içermiyor**. `cosa.set_schedule` yalnızca modu `schedule` yapıyor. API payload, haftalık geçişler, geçici profil override'ı ve rollback için yetkili anonimleştirilmiş fixture / canlı test gerekir. Yeni endpoint/bilinmeyen parametre uydurma.
- Eski servis handler'ları `hass.data[DOMAIN]` içindeki tüm coordinator'ları dolaşıyor. **AI hiçbir zaman bu global servisleri çağırmamalı**; yalnız kendi endpoint'ine bağlı, seri ve güvenlik denetimli gateway kullanılmalı.

### 3.3 Uygulama başlamadan önce kaynak kodu denetimleri

1. Config entry setup/unload, service handler ve coordinator refresh yaşam döngüsünü haritala.
2. Entity registry üzerinden mevcut unique ID ve cihaz eşleşmelerini testle sabitle.
3. `number.py` içinde `float(high or 0.2)` / `float(low or 0.1)` kullanımının geçerli 0.0'ı değiştirdiği gibi uç durumları kaydet; ilgili regresyon testiyle minimal düzelt.
4. Eski servislerde top-level histerezis varsayılanları ile nested değerlerin tutarlılığını incele.
5. `climate.py` optimistic değerleri ve `hvac_action` turbo gösterimini fiziksel ölçüm olarak kullanma. Raw `combiState` ve doğrulanmış gerçek hedef kullan.
6. Cosa tahmin/rapor verileri hâlihazırda her 15 saniyede çekiliyor. AI ek okuma sorgusu oluşturmasın. Ayrı optimizasyon olarak cache/rate-limit yapılacaksa eski entity davranışında regresyon olmayacağını kanıtla.
7. Mevcut debug/info loglarında API payload/response bulunuyor; yeni kodda hassas veri redaksiyonu, token/email/password içermeyen diagnostics. Eski log davranışında gerekli güvenlik düzeltmelerini ayrı testle.
8. Cosa/Nuvia farklı cihaz modellerinin alan ve özellik farklarını keşfet; API isteklerinde yeni davranış doğrulaması olmadan otomatik yazma yapma.

## 4. Hedef mimari ve dosya yapısı

Yeni dosyalar öneridir; mevcut modülleri gereksiz yere yeniden yazma.

```text
custom_components/cosa/
  __init__.py              # setup, shutdown, entry-local motor bağlama
  api.py                   # mevcut client; yalnız doğrulanmış yetenekler
  const.py
  climate.py               # mevcut entity; gerektiğinde akıllı durum attribute'u
  config_flow.py           # options flow, güvenli kullanıcı aktivasyonu
  sensor.py
  binary_sensor.py
  number.py
  switch.py
  select.py                # yeni çalışma modu/strateji gerekiyorsa
  button.py                # model sıfırlama
  services.yaml
  strings.json
  translations/
    en.json
    tr.json
  adaptive/
    __init__.py
    types.py               # immutable sample, forecast, model, decision
    normalize.py           # API -> doğrulanmış termal snapshot
    history.py             # Recorder/Cosa rapor bootstrap, eşleştirme
    storage.py             # versioned, bounded per-entry store
    thermal_model.py       # RC model, fitting, drift, uncertainty
    forecast.py            # Cosa hourly zaman serisi ve fallback
    predictor.py           # ileri simülasyon, ETA ve tahmin doğrulama
    schedule.py            # doğrulanmış haftalık plan/yerel onaylı plan
    habits.py              # manuel tercihler ve program önerisi
    optimizer.py           # aday planları değerlendir, control intent
    safety.py              # durum ve capability kapıları
    command_gateway.py     # tek endpoint, lock, rate limit, journal
    engine.py              # orkestrasyon
    diagnostics.py         # kişisel veri içermeyen metrikler/açıklama
tests/
  fixtures/
  test_normalize.py
  test_thermal_model.py
  test_forecast.py
  test_history.py
  test_predictor.py
  test_schedule.py
  test_habits.py
  test_safety.py
  test_command_gateway.py
  test_integration.py
  test_migration.py
.github/workflows/
  validate.yml
  hassfest.yml
  release.yml
  tests.yml
```

```mermaid
flowchart TD
 A[COSA coordinator snapshot] --> B[Normalize ve doğrula]
 B --> C[Yerel geçmiş ve model deposu]
 C --> D[Termal model]
 C --> E[Alışkanlık öğrenme]
 B --> F[COSA saatlik forecast]
 D --> G[Sıcaklık ve ETA tahmini]
 F --> G
 E --> H[Onaylı program]
 H --> I[Optimizasyon]
 G --> I
 I --> J[Güvenlik kapısı]
 J -->|İzinli| K[Endpoint command gateway]
 J -->|Engelli| L[Gözlem ve açıklama]
 K --> A
```

**Yaşam döngüsü:** Coordinator başarılı yeni veriyi alır → snapshot doğrulanır → hafif event kaydı → 5 dakikalık termal pencere → gerektiğinde arka planda fit → tahmin/plan hesaplanır → yalnız active + tüm güvenlik koşulları sağlandığında command intent yürütülür. Motor tek entry'ye bağlı olmalı; setup/refresh listener'ı bir kez kurulur, unload'da listener/timer/task iptal edilir, model flush edilir. Event loop bloklanmamalı. Mevcut HA minimum sürümünü destekleyen API'ler kullan; gerekirse açıkça uyumluluk stratejisi ve test matrisi oluştur.

## 5. Aşama 0 — temel güvenlik, veri ve capability doğrulaması

### Yapılacaklar

- GitHub HEAD, release/tag geçmişi, yerel branch değişiklikleri ve minimum HA sürümünü kontrol et.
- İlgili kaynakları incele; mevcut test davranışını golden tests ile kaydet; mümkünse bağımlılıkları sabitle ve CI'da çalıştır.
- API cevabını temsil eden **anonimleştirilmiş** fixture'lar oluştur. Canlı kullanıcı hesabı veya gerçek adres/cihaz kimliği gerektirme.
- Bir endpoint için capability durumu oluştur: `forecast_hourly_verified`, `schedule_read_verified`, `temporary_target_verified`, `timer_rollback_verified`, `window_state_verified`, `heating_only_verified`, `hysteresis_write_verified` gibi.
- Her capability için `unknown / unsupported / verified`, doğrulama kaynağı ve firmware/API şeması kaydı tutulmalı. Mock testi ve fiziksel doğrulamayı birbirinden ayır.
- Şema tanımları için güvenilir runtime örnekleri yoksa mock fixture'da bilinmeyen alanı açıkça belirt; özellik çalışma zamanı sırasında yeteneği test ederek veya kullanıcının onaylı yerel programı ile güvenle sınırlansın.
- Çalışma modu `off`, `learning` ve gelecekte `active`: migration'da off. Active yalnız safety kapısı sonrası kullanılabilir.

### Kabul

- Mevcut entegrasyon aynı şekilde kurulur ve çalışır.
- AI kapalıyken API çağrıları ve cihaz kontrolü değişmez.
- Her yeni alan için kaynak/semantik/unknown davranışı belgelenir.
- Cosa kullanıcı adı, parola, token, gerçek ev bilgisi test fixture'a, git'e veya log'a girmez.

## 6. Aşama 1 — veri toplama, Recorder geçmişi ve kalıcı model

### 6.1 Normalize edilmiş örnek

```json
{
  "schema_version": 1,
  "timestamp_utc": "2026-12-12T04:00:00Z",
  "indoor_c": 22.0,
  "outdoor_c": -3.0,
  "outdoor_source": "cosa_forecast",
  "outdoor_age_seconds": 120,
  "effective_target_c": 23.0,
  "profile": "home",
  "mode": "schedule",
  "heating_request": true,
  "connected": true,
  "window_state": "closed",
  "calibration_c": 0.0,
  "hysteresis_low_c": 0.2,
  "hysteresis_high_c": 0.1,
  "heating_fraction": 0.8,
  "sample_coverage": 1.0,
  "quality_flags": [],
  "source": "coordinator"
}
```

Örnek yalnız tasarlanan dahili şemadır; bu alanların tümünün Cosa API'de aynı adla mevcut olduğu anlamına gelmez. Tanımsız değerler null/unknown. Olayları UTC; haftalık programı HA yapılandırılmış yerel saat dilimine göre hesapla. DST ve gece yarısı testleri yaz; sistem Türkiye dışındaki kullanıcılarda da çalışmalı.

### 6.2 Sampling

- Mevcut 15 saniyelik başarılı coordinator güncellemesini dinle. Yeni polling yok.
- Termal öğrenme için 5 dakikalık pencere; 288 pencere/gün. Pencere içinde kombi ON süresini geçerli gözlem aralıklarının zaman ağırlıklı oranı olarak hesapla.
- ON/OFF geçişleri, gerçek hedef/mod/option değişiklikleri, açık pencere, bağlantı ve kalibrasyon değişimleri ayrıca event olarak kaydedilmeli.
- Aynı payload / tekrar snapshot sayısı yapay eğitim örneği yaratmamalı. Yeni ölçüm timestamp'i yoksa receipt time ve kalite bayrağı kullan; değişmeyen değer tek başına stale anlamına gelmez.
- Bağlantı kesintisini ileriye doldurarak heat_fraction üretme. Geçerli kapsama eşiği (ör. %80) altında periyot reddedilir. Aşırı zaman boşluklarında segment kır. Eski/gelmeyen veri için OFF varsayma.
- İsteğe bağlı ham kısa süreli olay halkası (ör. 7 gün), 90 gün 5 dk özetleri ve ayrı sınırlı prediction/decision journal. Retention kullanıcı tarafından ayarlanabilir; 90 gün yaklaşık 25.920 pencere/cihaz. Maksimum kayıt/byte sınırı ve prune testleri ekle.
- Normal durum her poll'da disk yazmaz; batch flush / HA Store gecikmeli kayıt; unload ve shutdown'da güvenli flush. Veriyi atomik, versiyonlu biçimde sakla.
- Config entry + doğrulanmış endpoint kimliğiyle namespace. Secret veya çıplak kişisel kimlikleri storage dosya adına dahil etme; gerekirse sabit hash. Cihaz yeniden eklenmesi ve farklı kullanıcı hesabına geçişte yanlış model devralma engellenmeli.

### 6.3 Tarihsel başlangıç

1. Mevcut entry'nin entity registry'sinden unique ID ve gerçek entity ID'lerini çöz. Sabit `sensor.cosa_temperature` varsayma.
2. Recorder API ile yalnız ilgili Cosa varlıklarının geçmişini al. Recorder kurulmamış, hariç tutulmuş veya purge edilmişse entegrasyon çalışmaya devam etsin.
3. Varsayılan ayrıntılı Recorder saklama süresi 10 gündür. Kullanıcının recorder retention ayarını otomatik değiştirme.
4. UTC olay akışlarını zaman hizasında birleştir; tek tek entity snapshot'ları eşzamanlı değilse timestamp farkını sınırlayarak eşleştir. Gaps/unknown durumları koru; uzun dönem saatlik istatistikleri on/off döngüsü gibi kullanma.
5. İlk bootstrap arka planda, kısıtlı batch'ler halinde ve Recorder executor mekanizmasıyla; HA sürüm uyumlu API kullan. Doğrudan veritabanına SQL yazma.
6. Cosa `reports.data` doğrulanmış zaman serisi içeriyorsa aynı saat dilimi/birim/ON semantiğiyle geçmiş örnek kaynağı olabilir. Özet veriler ısıtma döngülerini yeniden oluşturmaya yetmiyorsa sadece bilgi amacıyla göster.
7. Kaynak önceliği (doğrulanmış coordinator ölçümü > eşleşen Recorder gerçek state > doğrulanmış rapor ölçümü), dedup ve watermark. Aynı veriyi tekrar import etme.
8. Kalibrasyon, firmware veya ısıtma ayarı değişikliği ile model rejimi değişirse segmentle ve güveni düşür; eski fiziksel modeli körlemesine sürdürme.

### Kabul

- Kapalı iken ek kayıt yok; learning modunda yalnız Cosa verisi alınır.
- 15 saniye poll ile 5 dk örnek oranları doğru; 0 değerleri kaybolmaz.
- Recorder eksik olsa da öğrenme çalışır.
- Restart/reload modelin korunmasını, storage bozuk/eksik olduğunda güvenli tekrar öğrenmeyi sağlar.
- Çok cihaz birbirine karışmaz; reset yalnız seçilen entry'nin adaptif verisini temizler, HA Recorder veya mevcut termostat ayarlarına dokunmaz.

## 7. Aşama 2 — termal öğrenme (RC model, sürekli eğitim)

### 7.1 Fiziksel model

Birinci dereceden başlangıç modeli:

```text
dT_i/dt = a * (T_o - T_i) + b * H + c
```

- T_i iç sıcaklık, T_o Cosa dış sıcaklığı, H geçerli periyotta 0–1 arası ısıtma talebi.
- t saat, a (1/saat) etkin ısı kaybı, b (°C/saat) ısıtma etkisi, c (°C/saat) diğer ortalama kazançlar. Katsayılar evden eve değişir.
- Isı kaybı ve ısıtma kapasitesini gerçek W/kWh olarak tanımlama. Tek iç sensör ve binary talep ile sadece etkin parametreler belirlenebilir.
- En azından a ve b negatif olamaz; fit fiziksel olarak makul sınırlar içinde. Cosa'nın gösterdiği iç sıcaklık ve dış meteorolojik veri kullanılacak.

Örnek discretizasyon (dt saat):

```text
T_next = T_now + dt * (a*(T_out - T_now) + b*H + c)
```

İlk sürümde zaman adımı 5 dk, kararlı nümerik simülasyon. Çok büyük dt veya veri boşluğunda eğitim yapılmaz.

İkinci aşama, belirgin termal gecikme/ataleti temsil etmek için gizli ısıtma durumu q:

```text
dq/dt = (H - q) / tau
dT_i/dt = a*(T_o - T_i) + b*q + c
```

q boyutsuz, tau saat. Alternatif iki düğümlü RC model ancak doğrulama hatasını gerçekten iyileştirirse. Sürekli ısıtma ve kapatma sonrası gecikmeyi birlikte açıklayabilmeli. Fazladan parametrelerin tanımlanabilirliği yoksa basit modele dön.

### 7.2 Eğitim algoritması

- İlk ısınma/soğuma epizotları ile sağlam medyan/EMA kestirimini baseline yap.
- Düzenlileştirilmiş least squares veya Recursive Least Squares (RLS), unutma faktörü ve ağırlıklandırma; parametrelerin fiziksel sınırlarını projekte et.
- Ani sıcaklık değişimi, açık pencere, explicit ventilation, turbo, veri aralığı, HVAC modu değişimi, kalibrasyon, yüksek güneş etkisi gibi sıra dışı segmentleri işaretle; doğrulanmamış etkileri kesin olarak sınıflandırma. Outlier rejection/robust loss kullan.
- Sıcaklık çözünürlüğü 0,1°C civarında olabilir: ham ardışık farkın gürültülü olduğunu dikkate al, 15–30 dk pencereyle başlangıç/tepe ve soğuma hızını değerlendir.
- Kombi off ile on dönemlerini ve farklı iç-dış sıcaklık farklarını ayrı örnekle. Düşük dış sıcaklık aralığında eğitim verisi yoksa extrapolation belirsizliğini büyüt.
- Isıtma sonrası tepe = off anından sonraki, yeni on/manuel/boşluk gelmeden gözlenen maksimum iç sıcaklık – off anındaki sıcaklık. Peak yoksa sıfır uydurma.
- Model düzenli güncellenir (ör. günde bir veya yeterli yeni geçerli pencere sonrası, CPU sınırıyla); drift detection hata artışı veya ayar/kalibrasyon değişiminde. Mevsim değiştikçe adapte olur.
- RLS/fit için küçük dizi/matris hesabı, sonlu sonuç kontrolü, singular/NaN koruması. Gerekirse model update'i executor'da.
- Eğitim ve validasyon zaman sıralı; rastgele karıştırılmış gelecek sızıntısı yok. Modelin önceki tahminleri gerçekte sonradan nasıl gerçekleştiğini karşılaştır.

### 7.3 Öğrenme durumu ve readiness

| Durum | Açıklama |
|---|---|
| disabled | Kapalı, kayıt/kontrol yok |
| collecting | Geçerli örnek/ısıtma döngüsü yetersiz |
| validating | Katsayılar var, geleceğe yönelik doğrulama birikiyor |
| ready | Belirlenen kalite ve kapsam eşiği karşılandı |
| degraded | Tahmin hatası artmış, dış veri eksik, drift veya yeni rejim |
| unavailable | Bağlantı, storage veya kritik kaynak sorunu |

Başlangıç için örnek readiness kapıları (gerçek beta sonuçlarıyla kalibre et): 7 farklı geçerli gün, 20 on/off döngüsü, yeterli on/off kapsaması, birkaç farklı dış sıcaklık bandı, 30/60 dk ileri tahmin için yeterli held-out örnek sayısı, kabul edilen MAE ve hata yüzdelikleri. Yaklaşık 14 günlük shadow test hedefi, kesin süre değil. Özellikle soğuk günlerde eğitim gerekebilir. Veri yeterliliği yoksa hiçbir koşulda zorla ready yapılmaz.

Güven skoru yalnız bir takvim yüzdesi değil; veri kapsamı, timestamp kalitesi, rejim uyumu, prospektif hata ve extrapolation riski ile ilişkilendirilmeli. Yüzde gösterilecekse kalibre edilmiş bir kalite endeksi olarak açıklanmalı; aksi halde low/medium/high. Bilinemeyen değer unknown.

### Kabul

- Aynı ev -3°C ve +6°C koşullarında, aynı iç sıcaklık ve ısı girdisiyle fiziksel olarak tutarlı farklı sonuç çıkarır; sabit dış sıcaklık IF tablosu yok.
- Farklı a/b/tau ile petek, yerden ısıtma, düşük yalıtım örnekleri öğrenilebilir.
- Negatif/sonsuz parametre ve hatalı ölçüm aktif plan üretmez.
- Model drift ve kalibrasyon değişikliğinde otomatik güven düşürür.

## 8. Aşama 3 — Cosa hava tahmini + dinamik tahmin motoru

Bu proje için kritik özellik: Cosa saatlik hava tahmininin **tamamı** (mevcut ekran sensörü yalnız ilk öğeyi kullanıyor) değerlendirilmelidir.

- Gerçek fixture üzerinden saat damgası (epoch saniye/ms/ISO), sıcaklık birimi, sıralama, duplicate ve kapsamı doğrula. Tahminin hangi saatte üretildiği veya alındığını ayır.
- Saatlik dizi UTC'ye normalize edilir; iki geçerli komşu saat arasında lineer interpolasyon. Zaman dışına tahmin uydurma.
- `currently` geçerli ise mevcut dış sıcaklık için kullanılabilir; aksi halde ilgili saate karşılık gelen `hourly` öğesi. İlk elemanın her zaman bugünkü saat olduğunu varsayma.
- Forecast yenilendiğinde ve her plan döngüsünde güncellenmiş iç sıcaklık ile tekrar hesapla; süre farkı anlamlıysa planı revize et.
- Eksik forecast bölümünde son güvenilir dış sıcaklık kısa süreli persistence olarak **düşük güvenli bilgilendirme** sağlayabilir. Aktif kontrol için stale timeout ve kapsam kapısı. Uzun eksiklik, bilinmeyen schema veya invalid forecast durumunda Cosa doğal programına bırak.
- Forecast 15 sn poll edilse bile aynı tahmini defalarca eğitim verisi olarak sayma. Güncel tahmin ile geçmiş gerçekleşmiş dış veri farklıdır; yeni tahmini geçmiş gözlem olarak yazma.
- Predictor 15, 30, 60, 120 dk sıcaklık tahmini ve ETA hesaplar. Her tahminin varsayılan ısıtma senaryosunu açıkla: mevcut talep sürüyor / mevcut doğrulanmış Cosa programı / planlanan kontrol. Gelecekteki kombi durumunu kesin olarak bildiğini iddia etme.
- Gerçekleşmesi mümkün olmayan hedef, ısıtma kapasitesi yetersizliği, 0°C/saat net artış, ısıtma yok veya horizon sonu -> ETA unknown/unreachable. Sonsuz döngü yapma.
- Tahmini değer, tahmin aralığı/hata ölçümü ve model versiyonu birlikte saklansın. T+30 gerçekleşince prediction kaydını timestamp toleransı içinde bağımsız ölçümle değerlendir.
- Her planın reason code'ları: `cold_forecast`, `warm_forecast`, `high_heat_loss`, `high_inertia`, `target_already_reached`, `data_unavailable`, `model_not_ready` vb.

### Somut örnek — gece hava değişikliği

Hedef: 07:00'de 24°C, mevcut iç sıcaklık 22°C. Öğrenilen ev için temsili a=0.02/saat, b=1.0°C/saat, c=0, H=1.

- T_out=-3°C iken 22°C'deki net artış 0.5°C/saat.
- T_out=+6°C iken aynı koşullarda net artış 0.68°C/saat.
- Sabit dış sıcaklık varsayımıyla birinci dereceden modelde 2°C artış yaklaşık 4.17 saat ve 3.03 saat sürer. Isıl gecikme dahil edilirse süreler farklılaşır.
- Cosa hourly forecast 02:00'de +6°C, 04:00'de +2°C, 06:00'da -3°C gösteriyorsa her 5 dk adımda değişen T_out ile ayrı simüle edilir. Başlangıç saati tek bir dış sıcaklık değerinden hesaplanmaz.
- Bu yalnız örnek katsayıdır; gerçek Cosa komutu 3 saat limitini aşıyorsa güvenli yöntem doğrulanmadan uzun süreli override oluşturulmaz. Zamanında erişilememe tahmini kullanıcıya gösterilir.

### Kabul

- Soğuk dalgası tahmin edilince başlangıç erkene, ısınma tahmin edilince gerektiğinde geçe planlanır.
- Şimdiki ve gelecekteki dış sıcaklık farklıysa simülasyon doğru saatleri kullanır.
- Stale/missing/bozuk forecast, zaman dilimi ve DST testleri geçer.
- Tahmin hatası ve belirsizlik canlı olarak değerlendirilebilir; gerçek veri yokken sayısal sonuçlar uydurulmaz.

## 9. Aşama 4 — Auto-Adapt (akıllı ön ısıtma)

### 9.1 Program kaynak önceliği

1. Cosa API'sinden doğrulanmış okunabilir haftalık program varsa mevcut planı kullan.
2. Güvenilir plan içeriği yoksa kullanıcı tarafından Home Assistant Cosa options flow içinde oluşturulan/onaylanan **yerel Cosa konfor planı** (gün, saat, mevcut Cosa profil seçimi) kullan; başka HA entegrasyonu gerekmez. Bu yerel planı Cosa'nın kendi programıyla aynıymış gibi gösterme.
3. Geçmiş schedule mode geçişlerinden çıkarılan tahminler sadece **öneri**. Onaysız tahmini saatlerde otomatik ısıtma başlatma.
4. Belirli bir sonraki konfor hedefi bilinmiyorsa Auto-Adapt pasif/observing olur. Mevcut manuel hedef ve ETA bilgisi gösterilebilir.

HA options flow üzerinde yerel plan oluşturulurken birkaç günlük profil seçimleri, saat formatı, çakışma, saat dilimi ve gece yarısından taşma doğrulanır. Bir sonraki geçiş istenen hedefin artması ise planlanır, azalma veya hedef zaten sağlanmışsa ön ısıtma gerekmez. Kullanıcının Cosa profil sıcaklığını değiştirmesiyle plan yeniden değerlendirilir.

### 9.2 Planlama algoritması

- Mevcut iç sıcaklık, q/ısıl durum, son kombi durumu, dış forecast ve hedef zaman ile ileri simülasyon yapılır.
- Konfor saatinden önce başlatılabilecek aday zamanlar (5 dk grid), normal Cosa davranışı ve uygun geçici kontrol senaryoları üzerinden değerlendirilir.
- Güvenli en geç başlangıç seçilir; bekleme boyunca evin soğuması ve halen geçerli gece hedefi simüle edilir. Yalnız (hedef - mevcut)/ortalama hız yeterli değildir.
- Tahmin hatasına uygun sınırlı güven payı; model güveni düştükçe otomatik komut engellenir. En erken başlangıç ve süre üst sınırı, doğrulanmış Cosa timer capability'si, kullanıcı tercihleri ve donanım güvenliğine bağlı.
- Plan 5 dakikada bir tazelenir; anlamlı değişim yoksa plan/komut tekrar edilmez. Başlaması geçmişte kalan plan yalnız güvenli süre içinde ve kullanıcı tercihiyle uygulanabilir.
- Somut karar record: plan_id, oluşturma zamanı, hedef zaman, hedef profil/sıcaklık, önerilen başlangıç, tahmini süre, confidence, reason codes, expiry.
- Çalışma sırasında yeni kullanıcı tercihi, program değişikliği, açık pencere veya bağlantı kaybı → plan iptali/suspend. Bitiminde normal Cosa programına dönülebildiği doğrulanmalı.

### 9.3 Cosa komut stratejisi ve hard gate

Buradaki en önemli risk, mevcut Cosa turbo'nun tam kapasite çalışması ve hedef sıcaklık parametresinin olmamasıdır. **Turbo komutunu otomatik ön ısıtma için varsayılan kullanma.** Ventilation da genel amaçlı early-stop komutu olarak kullanılmayacak.

Aktif Auto-Adapt ancak aşağıdakilerden biri gerçek API/firmware üzerinde doğrulanırsa etkinleştirilebilir:
- Belirli mevcut hedef profiline bağlanan, cihaz/bulut tarafından sınırlandırılmış süreli ve sıcaklık limitli override; süre dolunca önceki güvenli moda döner.
- Aynı güvenlik garantilerini sağlayan, geri dönüş davranışı ve sonrası plan geçişi test edilmiş başka **mevcut Cosa** mekanizması.

`set_mode` parametreleri ve `rollback` alanı tek başına yeterli kanıt değildir. HA offline olsa bile override'ın güvenli sona ermesi kanıtlanmalı. Doğrudan kalıcı manuel profil veya tüm targetTemperatures set'ini yazıp HA zamanlayıcıyla geri almak güvenli otomatik override değildir. Bu yetenek doğrulanamıyorsa **Auto-Adapt öneri modu** (başlangıç saati ve tahmin) tamamlanır; otomatik uygulama bilinçli olarak bekletilir.

### Kabul

- Plan okuma yeteneği + gerçek güvenli override olmadan Cosa'ya tek otomatik komut gitmez.
- Kullanıcı normal programında değişiklik yaptığında plan güncellenir.
- Saat 07:00 hedefi için -3°C ve +6°C senaryolarında farklı başlangıç.
- Aynı hedefe tekrarlanan komut yok. Saat geçişinde duplicate/offline request yok.
- Gerçek cihazda ayrı beta izinleriyle timeout, rollback, HA restart/internet kesintisi testleri ve read-back kanıtı.

## 10. Aşama 5 — adaptif histerezis, erken kapatma ve kontrol optimizasyonu

### 10.1 Histerezis

Cosa'da standart mantık, doğrulanması koşuluyla:

```text
T_on  = target - pidWindowLow
T_off = target + pidWindowHigh
```

Thermal model ile aşım, tolerans dışı süre ve döngüler tahmin edilir. Örnek hedef 23°C, off=0.1°C, kapanış sonrası beklenen artış 0.35°C ise beklenen peak yaklaşık 23.45°C olabilir. Isıl atalet her döngüde aynı olmayabilir. Stop tolerance'ı 0.0 yapmak bile hedef 23°C'ye varmadan kapatmayabilir; negatif değer uydurma.

- İlk özellik **histerezis önerisi**: kullanıcıya mevcut/önerilen değer, beklenen etki ve belirsizlik göster.
- Öneriler 0–2°C cihaz sınırına, 0,1°C adımına, kullanıcı konfor sınırlarına ve üretici/donanım min on/off gereksinimlerine uyacak. Konfigürasyon aralığının tamamı tüm sistemler için güvenli kabul edilmez.
- Modelin gerçekten optimumu desteklediği yeterli veri olmadan sıfır veya çok dar eşik seçme.
- Örnek konservatif beta: yalnız kullanıcı onayıyla tek adımlık (0,1°C) değişiklik ve bir sonraki değerlendirmeye kadar yeterli gözlem (ör. 24 saat). Öncesi/sonrası karşılaştırması.
- **Kalıcı histerezis yazımı** HA offline olduğunda kendiliğinden geri dönmeyebilir. Otomatik sürekli yazım ancak desteklenen ayarların güvenli sınırları ve gerçek cihaz davranışı kanıtlandığında ayrı explicit opt-in ile; ilk kararlı sürüm öneri ağırlıklı. Kalıcı değişiklik kullanıcı onayında açıkça belirtilir.
- Orijinal değer + son AI tarafından onaylı değer + timestamp journal. Kullanıcı değeri değiştirirse restore etme; kendi yazdığın değeri tekrar doğrulamadan geri almayı deneme. Offline ise restorasyon garantisi verme; reconnect'te reconcile ve kullanıcıya müdahale gerekirse bildir.

### 10.2 Erken kapatma

- q/tau modeli ile kapanış sonrası beklenen peak ve yükselme süresi hesaplanır.
- Hedef aşımını azaltmak için doğru on/off kontrafaktüel simülasyonları karşılaştırılır.
- Doğrudan kombi kapatma, frozen veya ventilation kullanma. Yalnız doğrulanmış geri dönüşlü hedef-temelli mekanizma varsa otomatik erken kapatma; yoksa öneri/simülasyon.
- Mevcut ısıtma cihazının anti-cycle koruması korunmalı. Cosa API 15 sn polling ve 60 sn timeout ile sert gerçek zamanlı röle PID/PWM uygun değil. En az cihaz üreticisinin izin verdiği çalışma/dinlenme kısıtına uyulmalı; belirsiz donanım tipinde agresif kontrol yok.

### 10.3 Model Predictive Control (MPC-lite)

İleriye dönük 2–6 saatlik horizon; 5–15 dk adımlı sınırlı aday planlar, doğrulanmış kontrol eylemleri. Gelecekteki Cosa native davranışı bilinmiyorsa konservatif simülatör veya yalnız öneri.

```text
J = w_comfort * sum(max(0, abs(T_pred - T_goal) - allowed_error)^2 * dt)
  + w_runtime * sum(heating_fraction * dt)
  + w_cycles * count(predicted_heating_transitions)
  + w_changes * count(command_intents)
```

Bu maliyet fiziksel enerji/kWh değil, **ısıtma talebi süresi** proxy'si. Konfor/tasarruf profilleri ağırlıkları değiştirir; hedef sıcaklık ve donma koruma sınırlarını gizlice değiştirmez. Kullanıcı onaylı tolerans kullanılacak; opsiyonlar örnek Konfor ±0.1, Dengeli ±0.2, Tasarruf ±0.4°C, cihaz ölçüm doğruluğu ve minimum döngüler öncelikli. Güvenlik hard constraint; ağırlıkla ihlal edilemez.

Hızlı çözüm: birkaç izinli preview planını numpy gerektirmeyen simülasyonla skorla. Max aday/horizon/CPU sınırı; zaman aşımında mevcut planı/güvenli normal modu koru. Daha ağır MPC solver zorunlu değil.

### Kabul

- Histerezis ve erken kapatma önerileri isabetli ve gerekçeli; desteklenmeyen komut otomatik çalışmaz.
- Min cycle kuralları, kullanıcı ayar değişimi ve archive/restore çakışma testleri.
- Model daha düşük hata/konfor dışı süreyi kanıtlayamıyorsa yeni strateji aktive edilmez.
- Çalışma sayısı arttığında veya model drift olduğunda güvenli suspend.

## 11. Aşama 6 — yalnız Cosa verileriyle alışkanlık öğrenme

Bu özellik Netatmo'nun doğrulanmış Auto-Adapt özelliğinden ayrı ve Cosa'ya özgüdür.

- Mod, profil ve gerçek hedef değişikliklerini yerel gün/saat ile kaydet. Weekday/weekend, gerekirse haftanın her günü ayrı.
- Kaynağı sınıflandır: `user_ha` (mevcut entity/service üzerinden açık komut), `ai` (journal + matching ack), `schedule` (doğrulanmış plan eşleşmesi), `external_unknown` (mobil uygulama/fiziksel cihaz/başka otomasyon; kesin kullanıcı tercihi sayma).
- Başarılı cihaz read-back ile komut eşleştir; geciken state, user race ve eşleşmeyen geçişi conservatively unknown işaretle.
- AI'ın kendi komutlarını, schedule geçişlerini, timer bitimini, açık pencere epizotlarını, OFF/frozen, istisnai günleri kalıcı alışkanlık öğrenimine katma.
- Cosa `auto` modu konum temelli geçiş yapabilir; bizim sistem konum almaz ve gerçek ev doluluğunu bildiğini iddia etmez.
- 15–30 dk saat dilimlerinde tekrar eden profil/target tercihleri ve geçiş zamanlarının robust medyanı; örneğin aynı gün türünde son 4 haftada ≥3 benzer doğrulanmış olay. Örnek eşikler beta ile tune.
- Hafta sonu ayrı model; tek seferlik değişiklikler geçici tercih; eski tercihlere unutma/ağırlık azaltma uygula.
- Öneri: günler, saat, mevcut Cosa profil, confidence, destekleyen olay sayısı, son görülme, reason. Kullanıcı kabul/ret, düzenleme, silme yapabilmeli.
- Haftalık program içeriği Cosa'ya yazılamıyorsa local accepted schedule (bkz. 9.1) veya yalnız öneri. `setSchedule` sabiti üzerinden keşfedilmemiş payload gönderme. Program değiştirme ayrı onaylı, etkisi ve geri dönme yoluyla.
- Kullanıcı tercihini AI'ın kendiliğinden yükseltip/düşürmesi yok. Manuel komut her zaman aktif planı keser. Tekrar aktive etme için kullanıcı seçimi ve güvenli sınırlar.

### Kabul

- Yapay dört haftalık kullanıcı olayları ile doğru saat/profil önerisi.
- AI komutları, schedule ve bilinmeyen dış değişiklikler yanlış alışkanlık yapmaz.
- Manuel komut, uyku/away/tatil, farklı haftalar ve saat dilimi testleri.
- Program değişikliği açık onay olmadan uygulanmaz.

## 12. Aşama 7 — Home Assistant arayüzü, options, varlıklar

Mevcut kullanıcıların HA climate entity ve preset'leri korunacak. Başlangıçta ayrı select/switch veya config entry options ile kontrol etmek daha geriye uyumlu. Sanal `Akıllı Isıtma` preset'i istenirse yalnız model ve yetenekler hazırken eklenir; Cosa API'ye gerçek mode="ai" gönderilmez. Eski `Evde/Uyku/Dışarı/Manuel/Otomatik/Haftalık` değerleri değişmez. Climate gerçek mode, effective target ve gerçek HVAC action bilgisi AI planından ayrı tutulur; optimistik plan gerçek sıcaklık gibi gösterilmez.

### Önerilen yeni varlıklar

Aşağıdaki suffix'ler yeni unique ID'ler içindir; gerçek entity ID'si HA registry tarafından atanır. Aynı device_info identifier kullan. Yeni varlıklar doğal HA platformlarında, Türkçe/İngilizce çeviriyle. Tanılamalar gerektiğinde default disabled; options altında feature yoksa varlıklar unavailable/disabled. Çok sayıda değişmeyen değerle recorder şişirilmez.

| Platform | Önerilen suffix | Açıklama |
|---|---|---|
| select | adaptive_mode | off / learning / active; active capability ve opt-in ile |
| select | adaptive_strategy | comfort/balanced/eco; yalnız kullanıcı sınırları içinde |
| switch | adaptive_preheat | Auto-Adapt isteği; hazır değilse aktif etmez |
| switch | adaptive_early_stop | Varsayılan kapalı, capability gate |
| switch | adaptive_hysteresis | Öneri modu/opt-in, kalıcı yazım ayrı onay |
| switch | adaptive_habits | İsteğe bağlı tercih analizi |
| sensor | adaptive_status | collecting, validating, ready, suspended, unavailable vb |
| sensor | adaptive_model_quality | Kalibre edilmiş kalite skoru veya güven sınıfı |
| sensor | adaptive_valid_samples | Geçerli eğitim örnek sayısı |
| sensor | adaptive_learning_days | Geçerli veri gün sayısı |
| sensor | adaptive_heating_rate | °C/h; mevcut dış/iç koşula göre |
| sensor | adaptive_cooling_rate | °C/h |
| sensor | adaptive_heat_loss | 1/h etkin kayıp katsayısı |
| sensor | adaptive_inertia | Öğrenilen aşım °C; tau/peak gecikmesi attribute |
| sensor | adaptive_response_delay | dakika |
| sensor | adaptive_time_to_target | dakika veya unknown |
| sensor | adaptive_prediction_15m | °C |
| sensor | adaptive_prediction_30m | °C |
| sensor | adaptive_prediction_60m | °C |
| sensor | adaptive_prediction_120m | °C |
| sensor | adaptive_next_preheat | UTC timestamp, HA yerel olarak gösterir |
| sensor | adaptive_next_comfort | UTC timestamp |
| sensor | adaptive_forecast_age | dakika |
| sensor | adaptive_mae_30m | °C |
| sensor | adaptive_mae_60m | °C |
| sensor | adaptive_last_decision | kısa reason code; policy sonucu |
| sensor | adaptive_today_heat_request | saat; veri kapsaması attribute |
| sensor | adaptive_cycles_today | gözlenen geçiş sayısı; gerçek alev sayısı değil |
| sensor | adaptive_hysteresis_suggestion | öneri; mevcut ve önerilen düşük/yüksek attribute |
| sensor | adaptive_habit_suggestion | kısa özet; ayrıntı sınırlı attribute veya options |
| binary_sensor | adaptive_control_ready | Tüm kontrol kapıları geçildi mi |
| number | adaptive_max_preheat | doğrulanmış süre sınırını aşamaz |
| number | adaptive_comfort_tolerance | izinli konfor toleransı |
| button | adaptive_reset_model | yalnız adaptif entry verisi; onay/koruma |
| button | adaptive_recalculate | yerel yeniden analiz; yeni ağ çağrısı yok |

Durum sensörlerinde enum/options ve translation_key uygun HA sürümüne göre. Sıcaklık, süre ve timestamp için doğru device class, native_unit, state_class; model güveni, tahmin ve öneri gibi değerlerin uzun dönem istatistik uygunluğunu ayrıca değerlendir. Unknown için None ve HA unavailable.

### Options flow

- İsteğe bağlı ilk kurulum: ısıtma tipi (bilinmiyor / petek / yerden ısıtma / uygun diğer; otomatik öğrenilecek), öğrenmeye izin, çalışma stratejisi.
- Mode: Off / Sadece öğrenme / Akıllı kontrol; active seçimi için capability listesi, ölçülen model durumu ve kullanıcı açıklaması.
- Otomatik ön ısıtma; erken kapatma; histerezis **öneri**; alışkanlık; maksimum ön ısıtma; tolerans; manuel override politikası; yerel program düzenleme.
- Veri saklama (30/60/90 gün, varsayılan 90), yerel veri silme/sıfırlama, redacted diagnostic export.
- Döngü/profil ayarlarını uzman seçeneklerinde tut. Kullanıcı ev tipi bilgisi model priors amacıyla, sensör ekleme zorunluluğu yok.
- Mevcut config entry sürümünde migration gerekiyorsa testle; kullanıcıya yeniden entegrasyon ekletme.
- Türkçe ve İngilizce README, opsiyon açıklamaları, HACS release info, örnek Lovelace YAML (isteğe bağlı; core arayüze özel proprietary kopya yok).

## 13. Aşama 8 — güvenlik, komut koordinasyonu ve fail-safe

### 13.1 Öncelik (en üstten aşağı)

1. Cosa'nın kendi fiziksel/firmware güvenlik koruması, frozen/OFF, güvenli cihaz türü.
2. Kullanıcı manuel komutları (HA, Cosa uygulaması, fiziksel cihaz; kaynak bilinmiyorsa dış değişiklik say).
3. Cosa açık pencere / ventilation / kullanıcı timer / child lock / bağlantı durumları.
4. Doğrulanmış mevcut Cosa haftalık planı veya açık onaylı yerel plan.
5. Adaptif öneri ve otomatik izinli plan.

### 13.2 Tek komut kapısı

- `CommandIntent`: endpoint, action, desired state, current generation, idempotency key, plan_id, expiry, reason, expected_previous_state.
- Entry bazlı lock ile tüm adaptif yazımlar seri. Manuel komutlar aynı lock/arbiter üzerinden kullanıcı-öncelikli; manuel komut isteği eski planı invalidate etmeli. Mevcut kullanıcı servislerinin davranışı değiştirilmeden entry'ye yönlendirilen yeni kontrol yolları güvenli olarak tasarlanmalı.
- Fresh successful raw snapshot ve `device.isConnected` şart. Mod/target/parametreleri validate et; expiry/generation karşılaştır.
- API ACK tek başına cihaz durumunun değiştiği kanıtı değil. Bounded read-back; request refresh cooldown; idempotent compare-and-set benzeri davranış. API timeout'ta komut sonucu bilinmiyorsa kör retry yapma, önce gerçek state'i yeniden al.
- En fazla belirlenmiş sıklıkta otomatik plan yazımı; örneğin 5–15 dk aralığında en az, histerezis yazımında ≥24 sa gözlem. Bu aralık güvenlik kanıtı değildir; cihazın minimum on/off gereksinimi ayrıca korunur.
- Pause/suspend durumunda yeni komut yok; plan ve nedeni kullanıcıya görünür. Mevcut termostat normal davranışını sürdürür.
- Kullanıcı komutu kaybolmasın: otomatik override'ın API response'u geç gelse de daha yeni manuel niyet üzerine restore/retry yapılmasın; gerekiyorsa kullanıcı öncelikli, doğrulanmış reconciliation.
- Restart/reconnect: journal oku, cihazın güncel modu/rollback/config ile karşılaştır, eski planı otomatik replay etme, model/forecast readiness yeniden kontrolü. Unknown timer sahibi ise dokunma.
- Store bozuksa observer'a dön; pending command safety journal doğrulanamıyorsa active açma.
- Model reset/unload hiçbir eski otomasyonu/sensör ayarını silmez; hâlihazırda doğrulanmış AI-owned override için safety cleanup mümkün değilse kullanıcıya açık uyarı. HA kapalıyken yeni komut gönderemeyeceğimiz gerçeğini gizleme.

### 13.3 Aktivasyon kontrol listesi

- [ ] Model ready, plan hedefi biliniyor, Cosa forecast valid, local saat doğru.
- [ ] Gerçek ısıtma tipi destekleniyor, OFF/frozen/cooling değil.
- [ ] Window state ve bağlantı güvenilir; kullanıcı timer veya manuel override yok.
- [ ] Sıcaklıklar/konfigürasyon/limitler güvenli ve beklenen değerlerle uyumlu.
- [ ] Geçici komut ve rollback semantiği donanım ile doğrulanmış.
- [ ] Kullanıcı ilgili özelliği explicitly etkinleştirmiş; active control seçmiş.
- [ ] Plan expiry, lock, no duplicate ve gözlem şartları sağlanmış.

Bir tanesi geçmiyorsa otomatik komut çıkmaz. Salt okunur tahmin ve öneri devam edebilir. Kod, mock ve gerçek cihaz testleri ayrı belirtilir.

## 14. Aşama 9 — metrikler, doğrulama ve beta kabul kriterleri

### Test matrisi (minimum)

| Senaryo | Beklenen sonuç |
|---|---|
| Eğitim verisi yok / yaz mevsimi | collecting, gerçek komut yok |
| Aynı ev -3 ve +6°C | Öğrenilen modele göre farklı ETA; soğukta daha geç ısınma |
| Akşam +6, sabah -3 forecast | Saatlik forecast ile başlangıç dinamik güncellenir |
| Dış veri eksik/güncel değil | Düşük güven, aktif plan yok |
| İyi/kötü yalıtım ve yerden ısıtma | Farklı öğrenilmiş parametre/atalet |
| q gecikmesi ve post-off yükselme | Kapanış sonrası peak doğru yönde öngörülür |
| Isıtma kapasitesi yetersiz | unreachable/unknown, sonsuz döngü yok |
| Pencere aktif/unknown | Kontrol suspend; mevcut koruma değiştirilmez |
| User OFF/frozen/cooling | Asla AI ısıtma komutu göndermez |
| Kullanıcı sıcaklığı değiştirir | Active plan revoke; AI beklentisi kullanıcı üzerine yazmaz |
| Timeout, 429 veya 5xx | Sınırlı retry; state reconcile, flood yok |
| ACK başarılı fakat read-back farklı | Kontrol başarısız/suspend; kör tekrar yok |
| HA restart / internet kaybı | Eski plan replay edilmez; doğrulanmış timer geri dönüşü test edilir |
| Çoklu termostat ve farklı config entry | Veri, ayar, komut, storage izolasyonu |
| 0.0 histerezis/kalibrasyon | Eksik değer gibi görülmez |
| Kalibrasyon ya da firmware değişimi | Eğitim segmenti ve confidence reset/degrade |
| Cosa raporu yanlış/eksik süre | Sahte enerji/ON miktarı çıkarılmaz |
| Recorder disabled/10 günlük purge | Yeni örneklerle öğrenmeye devam |
| Tarihsel veri / canlı veri çakışması | Duplicate yok; UTC eşleşmesi |
| Saat dilimi/DST/gece yarısı | Program doğru yerel zamanda |
| Alışkanlık verisi AI veya schedule | Öğrenmeye manuel tercih olarak girmez |
| Hysteresis restore race | Yeni kullanıcı değişikliği korunur |
| Config reload/unload | Tek listener, task ve storage düzgün kapanır |
| Eski HACS sürümü üzerine upgrade | Entity ID/unique ID, servis ve config entry korunur |
| Storage bozulması/versiyon değişimi | Güvenli recovery; aktif kontrol kapalı |
| Büyük geçmiş ve uzun süre | Disk, CPU, HA event loop sınırları |

### Doğrulama yöntemleri

- Saf matematik modülleri için deterministik unit test; sentetik RC ve yüksek atalet verileri, fixed seed ve zaman sıralı holdout.
- Mock aiohttp / mevcut API adapter sözleşme testleri: tam Cosa response shape, eksik/null/string/uyumsuz veri, response ok=0, timeout, bağlantı, rate limit.
- pytest ve desteklenen HA sürümleriyle entegrasyon testleri (config entry setup, entity registry, options, unload, services, migration). Repoda şu anda görünür test paketi yok, eklenecek.
- Mevcut servislerin API payload golden testleri ve legacy preset/unique ID'ler.
- Model cross-validation: 30/60 dk MAE, signed bias, 90. percentile absolute error, ETA median absolute error, başarılı konfor saati yüzdesi. Her metrik için n ve kapsama.
- Örnek hedefler: 30 dk MAE ≤0.2°C, 60 dk MAE ≤0.3°C, ETA medyan mutlak hata ≤15 dk. Bunlar **test hedefi**, her ev için garanti değil. Baseline (basit persistence/medyan hız) karşılaştırması olmadan model ready sayılmasın.
- Konfor dışı derece-saat, maksimum aşım, cycle count, gözlenen heat_request dakika ve API yazım sayısı. ON süresini gerçek tüketim olarak değerlendirme. Hava/target koşulları farkını normalize etmeden tasarruf yüzdesi yayınlama.
- Shadow Mode replay ile kontrol kararının ne olacağını kaydet; karşı olgusal tasarruf ölçülmüş gerçek sonuç diye sunulmasın.
- 90 günlük data worst-case test, kayıt boyutu ve computation profiling. En az düşük kaynaklı HA platformlarına uygun.
- Tüm testlerde otomatik gerçek API writes **mock**. Gerçek Cosa testi yalnız proje sahibinin kendi test cihazında, kontrollü sıcaklık ve zaman sınırlarıyla, açık onayla ve normal kontrol geri dönüşü izlenerek yapılır.
- Test raporunda çalıştırılan komut, HA/Python sürümü, geçti/kaldı, skip nedeni, gerçek cihazda henüz doğrulanmamış noktalar.

## 15. Kullanıcıya gösterilecek karar örnekleri

- "Sabah 07:00'de Evde profili 24°C. COSA saatlik tahmini 06:00'da -3°C gösteriyor; mevcut termal modele göre başlangıç 03:45 öneriliyor. Model hazır, ancak güvenli süre kısıtı nedeniyle otomatik başlatma mümkün değil."
- "Dış hava 6°C, daha az ısı kaybı bekleniyor. Ön ısıtma tahmini 75 dk; son plan +20 dk güncellendi." (Temsili)
- "Kombi kapanışından sonra ortalama 0,3°C artış gözlendi; durma toleransı için 0,1°C azalma öneriliyor."
- "Model doğrulama hatası yükseldi; Cosa normal programına bırakıldı."
- "Manuel sıcaklık değişikliği algılandı; adaptif plan askıya alındı."
- "Hafta içi 18:30 civarında Evde profili tercih edildi. Program önerisini onayla." (Yalnız doğrulanmış manuel geçmiş varsa)

## 16. GitHub ve HACS: geliştirmeyi ve yayınlamayı doğrudan depodan yapma

Depo public ve salt-okunur erişim doğrulandı. GitHub sahibinin yazma yetkili hesabı bağlandığında, Codex Cloud veya VS Code/CLI üzerinden branch, commit, PR, Actions ve release iş akışı mümkün. Bu doküman tek başına herhangi bir kodu GitHub'a göndermemiştir.

### 16.1 Codex Cloud (GitHub doğrudan) — tercih edilen alternatif

1. Codex web/Cloud ortamını aç: https://chatgpt.com/codex .
2. GitHub hesabını bağla; sadece gerekli `ahamitd/cosa-homeassistant` deposuna erişim yetkisi ver. İhtiyaç dışında hesap kapsamı isteme.
3. Depoyu seç, varsayılan branch'i ve ortamı doğrula. Tarayıcıdaki/uygulamadaki güncel arayüz etiketleri değişebilir.
4. Bu Markdown dosyasını task'a ekle veya içeriğini yapıştır; ilk aşağıdaki görev talimatıyla bütün aşamaları yönetmesini iste.
5. Codex dal üzerinde değişiklik üretir, test eder ve inceleme için PR oluşturabilir (hesap/ortam yetkisine bağlı).
6. Fiziksel termostat testleri cloud test ortamında otomatik olarak yapılmış sayılmaz. Cosa credential'larını Codex task'a veya GitHub Actions secret'ına koyma; cihaz testi kendi HA'da ve açık onayla.
7. Beta ve kararlı release'i yalnız ilgili kontrol listesi tamamlanınca oluştur.

### 16.2 VS Code / yerel Codex

Var olan clone varsa yeniden indirme. Temiz çalışma dizininde:
```bash
git clone https://github.com/ahamitd/cosa-homeassistant.git
cd cosa-homeassistant
git status --short
git fetch --tags origin
git switch main
git pull --ff-only origin main
git switch -c feature/adaptive-heating
```
Mevcut local değişiklikleri overwrite/reset etme. Markdown'ı proje kökünde geçici olarak bulundur veya Codex'e dosya olarak ver. Repoda kalıcı olarak eklemek isteniyorsa `docs/ADAPTIVE_HEATING.md` uygun; tek bir doküman oluştur, gereksiz kopya yok.

Yetkiyi doğrulamak için `gh auth status` ve `git remote -v` (token'ı yazdırma). Hesap bağlı değilse kullanıcı GitHub'ın resmî login akışıyla yetkilendirsin. Değişikliklerin review edilmesinden önce push/merge politikasını net tut.

Geliştirme branch'i testleri tamamladıktan ve gönderim yetkisi verildikten sonra:
```bash
git status --short
git diff --check
# Projenin tanımlı lint / pytest / integration test komutları
git add custom_components/cosa tests .github/workflows README.md CHANGELOG.md
git diff --cached --stat
git commit -m "feat: add COSA adaptive heating engine"
git push -u origin feature/adaptive-heating
gh pr create --base main --head feature/adaptive-heating --title "COSA Adaptive Heating" --body-file /path/to/pr-notes.md
```
PR body file'ı önceden oluştur veya GitHub UI'da gir; örnekteki yol placeholder. Commit'leri aşamalara göre küçük tut. Mevcut repo branch/tag kuralları, sürüm biçimi ve yetkiler esas. Force push yok; CI başarısızsa nedenini düzelt.

### 16.3 Beta / release politikası

- GitHub Actions mevcut: `validate.yml` HACS + Hassfest, `hassfest.yml` ayrıca, `release.yml` **published release** event'i ile custom_components/cosa içeriğini `cosa.zip` yapıp asset olarak yüklüyor.
- Yeni test workflow ekle, PR ve push'ta unit + HA integration tests, lint/compile/import check. Uygun HA 2024.1.0 ve modern sürüm matrisi veya minimumun açıkça belgelenip onaylanmış yükseltilmesi. Mevcut HA min bilgisini sessiz değiştirme.
- Depoda tag `v1.0.6.1` bulundu, ancak HEAD ile aynı commit olmadığı görülüyor; release için gerçekten dağıtılan tag manifestini kontrol et. Eski tag'i overwrite/force etme.
- Sürüm örneği: `1.1.0b1` veya repo/HACS'ın doğruladığı beta formatı; manifest/tag normalize tutarlılığı ve HACS sıralaması test edilir. Bu yalnız öneri; mevcut en yeni sürümden büyük, geçerli benzersiz tag seç.
- `hacs.json` içindeki `filename: "cosa"` ve release workflow'unun `cosa.zip` çıktısının mevcut HACS download davranışıyla uyumunu doğrula (`zip_release`/filename ayarına kör değişiklik yapma). HACS release paketinde tüm Python modülleri, translations ve manifest doğru dizinde olmalı.
- Release workflow yetkileri minimum kapsamla (`contents: write` yalnız asset işi vb.), deprecated upload action varsa doğrulanmış modern alternatif, artifact check. Release paketi secret, gerçek fixture, gereksiz cache veya test verisi içermez.
- HACS bir repo içinde tek custom integration bekler. Yeni domain/repo açma; `cosa` korunur.
- **Shadow beta:** önce öğrenme motoru varsayılan off, aktivasyon learning; otomasyon kontrollü beta olmadan kullanılamaz. GitHub prerelease olarak işaretle. Kullanıcının kurulu stabil sürümü yanlışlıkla beta'ya yönlenmesin; HACS'ta pre-release seçim davranışını test et.
- **Active beta:** gerekli cihaz yetenekleri ve rollback fiziksel testlerle kanıtlanmış ise sadece açıkça etkinleştiren test kullanıcısı; unsupported cihazlarda read-only. 14 gün ve yeterli model/komut kayıtları, hatalar için issue süreci.
- **Kararlı yayın:** CI yeşil, model ve güvenlik kabul kriterleri, betadan regresyon gelmemiş, HACS upgrade/downgrade ve restart test edilmiş, README/CHANGELOG/TR-EN release note tamam, proje sahibi açıkça onaylamış.
- Eski sürüme dönüş: HACS'ta önce AI'ı disable/suspend, gerekiyorsa doğrulanmış AI-owned override/ayarın geri dönüşünü kullanıcıya göster, ardından önceki sağlam tag'e downgrade + HA restart. Storage migration downgrade stratejisi ve backup. Geri dönüş için otomatik kalıcı değişiklik yapılmışsa offline durumunun sınırlaması açık.
- Stable sürümde öneri/öğrenme hazır, fakat otomatik kontrol API yeteneği doğrulanmadıysa **bu gerçeği release notes'ta belirt**. Güvenli kısmın yayınlanması mümkündür; doğrulanmamış özelliği çalışıyor gibi yayınlama.

Örnek release komutları (yalnız gerçek sürüm, commit, gerekli izin ve onay doğrulanınca):
```bash
# ÖRNEK: test edilmiş uzak commit üzerinde draft/prerelease.
# VERSION ve COMMIT değerleri gerçek tag/commit ile belirlenmeli.
gh release create "v${VERSION}" --target "${COMMIT}" --title "COSA ${VERSION} (Beta)" --notes-file release-notes.md --prerelease --draft
# Draft'ı kontrol et, owner onayı sonrası yayınla; release workflow ve asset'i kontrol et.
# Stable sürüm için ayrı, benzersiz tag ve owner onayı gerekir.
```

## 17. Aşama teslim ve kabul tablosu

| Milestone | Teslim edilecek | Aktif kontrol |
|---|---|---|
| M0 | Repo audit, capability contract, legacy golden tests, güvenlik switch | Hayır |
| M1 | Collector, versioned storage, Recorder/Cosa geçmiş bootstrap, entity diagnostics | Hayır |
| M2 | RC model, öğrenme/validasyon, forecast/ETA, shadow beta | Hayır |
| M3 | Program/ön ısıtma planı, dinamik Cosa forecast, öneriler | Yalnız doğrulanmış geri dönüşlü komut |
| M4 | Erken kapatma/histerezis önerileri, MPC-lite preview | Ayrı capability ve izin, aksi halde hayır |
| M5 | Alışkanlık öğrenme, kullanıcı onaylı program, options/UI/l10n | Yalnız onaylı plan + M3 kapıları |
| M6 | CI, gerçek beta doğrulaması, migration, README, release assets ve rollback | Güvenli test ve owner onayı |

Tek dosya tüm geliştirme kapsamını içerir; **her milestone ayrı doğrulanmalıdır**. Kod bağımsız modüllerde paralel geliştirilebilir, ancak güvenlik bağımlılıkları tamamlanmadan aktif kontrol açılamaz. Öneri-only sonuç yetersizlik değil, cihaz API'sinin doğrulanmamış sınırına doğru davranıştır.

## 18. Codex'ten istenen son rapor (her aşama/PR)

- İncelenen commit ve mevcut branch.
- Yapılan dosya değişiklikleri, algoritma/safety tasarımı.
- Gerçek API ile teyit edilen / sadece mock olan / doğrulanması beklenen alanlar ve davranışlar.
- Yeni HA varlıkları, options, migration ve legacy davranış.
- Test komutları, sonuçlar, kapsama/performans ve kalan hatalar.
- Gerçek cihazda kontrollü test için adım adım güvenlik kontrolü; örnek çıktı gerçek cihazdan ölçülmüş değilse etiketle.
- PR linki ve CI durumu (varsa); hangi release'in gerçekten oluşturulduğu (varsa).
- Owner onayı bekleyen beta/stable yayın ve kalan blocker'lar. Başarılı olmayan işlemi başarılı diye raporlama.

### Codex task mesajı (kopyala ve ver)

> ahamitd/cosa-homeassistant deposunu en güncel main üzerinden incele. Ekteki COSA Adaptive Heating Markdown şartnamesindeki bütün aşamaları, güvenlik kapılarını ve kabul kriterlerini uygulayarak gerçek kodu geliştir. Mevcut Cosa varlıkları, API ve HACS uyumluluğunu koru. Yalnız Cosa verilerini kullan ve mevcut forecast.hourly serisindeki gelecekteki sıcaklık değişimlerini öğrenilen termal modele dahil et. Harici API/sensör ekleme. Önce gözlem ve öneri motorunu tam çalışır hale getir; gerçek cihaz davranışı doğrulanmamış komutları otomatikleştirme. Testleri, belgeleri, çevirileri ve CI'ı tamamla. Ayrı feature/adaptive-heating dalı ve PR üzerinde çalış; doğrudan main'e yazma. Fiziksel beta testleri ve release kabul kriterleri geçmeden, proje sahibinin onayı olmadan kararlı yayın yapma. Gerçek API sınırlamalarını ve varsa bloke kalan kontrol özelliklerini raporla. Plan önerisiyle kalma; yetkili ve güvenli olan bütün geliştirme işlerini tamamla.

## 19. Kaynaklar

Gözden geçirilen resmî kaynaklar ve mevcut depo (URL'ler Codex tarafından doğrulanabilir):

- [Cosa kaynak deposu](https://github.com/ahamitd/cosa-homeassistant)
- [Cosa incelenen commit](https://github.com/ahamitd/cosa-homeassistant/tree/e5a5e130aa0067d67ee31a92134b2cc2c21e94da)
- [Netatmo – Anticipation / Auto-Adapt](https://helpcenter.netatmo.com/hc/en-us/articles/31975595742098-How-does-the-Anticipation-work)
- [Netatmo – Auto-Adapt sınırlamaları](https://helpcenter.netatmo.com/hc/en-us/articles/5603983602194-Auto-Adapt-is-not-working-properly-What-should-I-do)
- [Netatmo – akıllı kontrol algoritmaları](https://helpcenter.netatmo.com/hc/en-us/articles/360021262251-How-do-smart-heating-algorithms-work)
- [Netatmo – PID öğrenme ve aktivasyon](https://helpcenter.netatmo.com/hc/en-us/articles/360021261931-Why-does-my-Thermostat-remain-in-Hysteresis-mode-even-when-I-try-to-activate-the-advanced-heating-algorithm-PID)
- [Netatmo – PID yeniden kalibrasyon](https://helpcenter.netatmo.com/hc/en-us/articles/360021008712-What-do-I-do-if-the-advanced-algorithm-PID-is-not-working-properly)
- [Netatmo – geçmiş veri formatı](https://helpcenter.netatmo.com/hc/en-us/articles/360025354512-How-can-I-download-the-data-history-for-my-products-How-are-they-interpreted)
- [Netatmo – enerji ürünleri kullanım kılavuzu](https://www.netatmo.com/document/7990be63-68fd-46ff-9d51-2aa4f9506fe9.pdf)
- [Netatmo – internet kesintisi](https://helpcenter.netatmo.com/hc/en-us/articles/360021262151-Will-my-products-still-work-if-my-internet-Wi-Fi-goes-down-or-if-there-is-a-power-cut)
- [Cosa v5 üretici kılavuzu](https://web-files.nuvia.com.tr/Cosa_v5_230V_Kurulum_Kullanim_Kilavuzu.pdf)
- [Home Assistant – Recorder](https://www.home-assistant.io/integrations/recorder/)
- [HA – veri toplama ve coordinator](https://developers.home-assistant.io/docs/integration_fetching_data/)
- [HA – config entries](https://developers.home-assistant.io/docs/config_entries_index/)
- [HACS – integration yayın şartları](https://www.hacs.xyz/docs/publish/integration/)
- [GitHub – releases](https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository)
- [Codex – geliştirici kaynakları](https://developers.openai.com/learn/codex)

**Son not:** Bu doküman gerçek Cosa kaynak kodu incelemesine dayanıyor; canlı Cosa hesabı/cihazı üzerinde API deneyi veya GitHub yazma işlemi yapılmadı. Netatmo'nun kapalı algoritması ve doğrulanmamış Cosa firmware davranışları kesinlikle varsayılmamalı.
