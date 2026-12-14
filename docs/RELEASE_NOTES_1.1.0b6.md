# COSA 1.1.0b6 — Hazır sensörler ve kalıcı tahmin doğrulaması

Yeni kurulumda bütün adaptif sensörler varsayılan etkindir. Tahmin, model kalitesi,
canlı/geçmiş örnekler ve hata sensörlerini tek tek açmak gerekmez. Önceki betada
entegrasyon tarafından kapatılan adaptif sensörler yükseltmede açılır. Kullanıcının
özellikle kapattığı varlıklar, eski entity/unique ID'ler ve eski sensör tercihleri
korunur. Öğrenme motoru sensörleri girdi olarak kullanmaz; doğrudan Cosa verisini okur.

Özellik modu yeni kullanıcıda hâlâ **Kapalı** başlar; **Yalnız öğrenme** seçilir.
Var olan öğrenme seçimi ve geçmiş kayıtlar korunur. Rapor geçmişinden oluşmuş
geçici başlangıç modeli aktif kontrol için doğrulanmış fiziksel model sayılmaz.

## Devam eden model doğrulaması

- Gerçekleşen 30/60 dakika tahmin hataları yeniden başlatmada korunur: en fazla
  400 sonuç ve yedi gün. Tahminin katsayıları ve model ailesi kaydedilir.
- Bekleyen tahminler yeniden başlatmadan sonra puanlanmaz; bağlantı boşlukları
  gerçekleşmiş ölçüm gibi doldurulmaz. Bozuk doğrulama bölümü termal geçmişi silmez.
- Yeni **30/60 dakika doğrulama örnekleri** sensörleri; MAE özniteliklerinde işaretli
  sapma, ampirik P90 mutlak hata, sabit sıcaklık karşılaştırması ve koşul kapsamı.
- Isıtma talebi değiştiğinde bile geçerli gelecek ölçümle tahmin hatası gösterilir.
  Kontrole hazırlık yalnız koşulu sürdüğü gözlenen model tahminlerini kullanır;
  sabit sıcaklık yedeği modeli doğrulanmış saydırmaz.
- Konfigürasyon, kaynak veya model türü farklı sonuçlar güncel kalite hesabına
  karıştırılmaz. Beş dakikalık tahmin başlangıçları örtüşür; örnek sayısı bağımsız
  deney sayısı değildir. Kalibre edilmiş güven aralığı iddia edilmez.

## Kurulum ve kapsam

HACS'tan `v1.1.0b6` yükleyin ve HA'yı yeniden başlatın. Mevcut **Yalnız öğrenme**
modu devam eder. MAE ilk geçerli gelecek ölçüme kadar bilinmiyor, örnek sayısı sıfır
olabilir. Öğrenme durumu, model türü ve örnek sayaçları birlikte değerlendirilir.

Ek Cosa API isteği veya otomatik cihaz komutu yoktur. Aktif ön ısıtma/erken kapatma
ve ayar yazımı hâlâ fiziksel yetenek ve bağımsız geri dönüş doğrulaması bekler.
30/60/90 günlük Cosa istek parametreleri henüz doğrulanmamıştır.

## English / validation

All adaptive sensors default to enabled. Upgrade only integration-disabled adaptive
sensors; preserve user disables and legacy entities. Completed prospective evidence
survives restart, with strict validation, bounded retention and model-family
isolation. Report all published forecast errors and use only scenario-matched,
non-persistence outcomes for readiness. No automatic device writes.

92 tests pass on HA 2024.1.0 / Python 3.12 and HA 2025.12.0 / Python 3.13. Tests
include registry upgrades, user-disable preservation, legacy Store compatibility,
isolated corruption, restart, connection gaps and changed-request outcomes. Ruff,
compile and runtime ZIP inspection pass. Physical command tests remain unperformed.
