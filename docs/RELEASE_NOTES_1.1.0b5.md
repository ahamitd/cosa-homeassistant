# COSA 1.1.0b5 — Sınırlandırılmış başlangıç hız modeli

`b4` raporları içe aktardı, fakat kullanıcının tek günlük verisinin kısıtsız RC fiti negatif ısı kaybı verdiği için ilk model çıkmadı. Bu sürüm fiziksel katsayı sınırlarını birlikte çözen bir fit kullanır; negatif katsayı işareti çevrilmez veya tek başına kırpılmaz.

Isı kaybı sıfır sınırına oturursa sonuç **Başlangıç hız modeli** olarak etiketlenir. Bu, evin ısı kaybetmediği veya dış havanın etkisiz olduğu anlamına gelmez; ısı kaybı bu veriyle belirlenememiştir. Isı kaybı sensörü bilinmiyor kalır, model ready=false olur.

## İşleyen kapsam

- Geçmişten geçici bir hız/atalet modeli ve kaynak bilgisi.
- Başlangıç modelinin geçmişte daha iyi olduğu ufuklarda koşullu sıcaklık tahmini.
- Daha kötü veya doğrulanmamış 60/120 dk ufuklarında açıkça etiketlenmiş sabit sıcaklık (persistence) tahmini. 15 dk çıktısı ayrı kalibre edilmiş değildir.
- Mevcut gözlenen ısıtma geçmişinden atalet durumunu başlatma.
- Görünür yeni **Adaptif model türü** sensörü; tahminlerin `basis` attribute'u.

Başlangıç hız modeli hava durumuna göre ön ısıtma/MPC planı üretmez. Hedef zaten karşılanmışsa ETA 0 olabilir; diğer ETA'lar ısı kaybı belirlenene kadar bilinmiyor kalır. Tam RC modeline ve aktif kontrole hazır sayılmaz.

## Evdeki verinin testi

Paylaşılmış gerçek rapordan türetilen geçmiş test bölümünde 30 dk MAE yaklaşık 0,20°C; persistence 0,23°C. 60 dk MAE yaklaşık 0,35°C; persistence 0,34°C. Bu yüzden uzun ufukta modelin daha iyi olduğu iddia edilmez. Bu değerler az sayıda interpolasyonlu, gelecekteki ısıtma isteği bilinen retrospektif örnekten gelir; bağımsız canlı tahmin başarısı değildir. Gerçek ileri hatalar ayrı birikmeye devam eder.

## Kurulum

HACS'tan `v1.1.0b5` seçip HA'yı yeniden başlatın. Yalnız öğrenme açık kalsın. Mevcut kayıtlar korunur. Tanılamada `model`, `model_source`, `model.kind` ve `prediction_basis`; cihaz ekranında **Adaptif model türü** kontrol edilir.

Otomatik cihaz komutları kapalıdır. Hedef, histerezis, kalibrasyon veya fiziksel korumalar değiştirilmez. 30/60/90 günlük Cosa sorgu parametreleri hâlâ doğrulanmamıştır.

## Validation

79 tests pass on HA 2024.1.0 / Python 3.12 and HA 2025.12.0 / Python 3.13. Added constrained optimum, confounded loss, excitation, horizon fallback and inertia initialization cases. Actual personal report values are used only for local verification and are not committed as fixtures. CI, lint, compile and runtime ZIP are checked before publication.
