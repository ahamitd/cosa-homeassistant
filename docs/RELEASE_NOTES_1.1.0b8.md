# Cosa 1.1.0b8 · Konforu koruyarak ısıtma talebini azaltma

HACS üzerinden bu ön sürümü kurup Home Assistant'ı yeniden başlatın. Mevcut öğrenme tercihi korunur. Yeni kurulumda **Yalnız öğrenme** seçilebilir. Bu sürüm termostata otomatik komut göndermez, hedefleri değiştirmez.

## İki yeni sensör

- **Konfor aralığında geçen süre (24 saat)** gözlenen sürenin yüzde kaçında oda sıcaklığının o anki hedefe ayarlanan tolerans kadar yakın olduğunu gösterir. Örneğin 22 °C hedef ve ±0,2 °C toleransla 21,8 ile 22,2 °C arasındaki ölçümler dahildir.
- **Isıtma talebi (24 saat)** aynı gözlemler sırasında Cosa'nın ısıtma talep ettiği dakikaları gösterir. Gaz tüketimi ve brülörün fiilî çalışma süresi bu veriden belirlenemez.

Niteliklerde gözlenen süre, hedef aralığının altında ve üstünde geçen dakikalar bulunur. Beş dakikalık tamamlanmış dilimlerde en az dört dakika geçerli ölçüm aranır. Yetersiz veride sensörler bilinmeyen kalır. İlk geçerli dilim için kurulumdan sonra yaklaşık 5–10 dakika gerekebilir. Son 24 saatlik sayaçlar yeni ölçümlerden oluşur. Geçmiş raporlardan konfor süresi türetilmez. Hedef ve mod geçişlerini kapsayan aralıklar, başarısız güncellemeler ve 45 saniyeyi aşan boşluklar sayılmaz. Yeniden başlatmada kayıtlar korunur. Tolerans değişince konfor hesabı yeniden başlar.

İki günü karşılaştırırken önce gözlem sürelerini, hedefleri ve dış koşulları kontrol edin. Hedef altında geçirilen süre artmışsa daha kısa çalışma tek başına iyileşme sayılmaz.

## Öneriler

İki saatlik sabit hedef simülasyonunda oda soğuksa konfor aralığına sürekli ısıtma kadar hızlı ulaşmak gerekir. Sonrasında beş dakikalık adımlarda aralık korunmalıdır. Ekonomi, bu koşulları sağlayan senaryolardan en kısa ısı talebini seçer. Dengeli seçenek hedefe yakınlığı da dikkate alır. Hiçbiri uygun değilse durdurma zamanı önerilmez. Planlı sıcaklık düşüşünden önce erken durdurma önerisi için modelin doğrulama eşiklerini geçmesi gerekir. Ön ısıtma simülasyonu beklerken mevcut alt sınırı ihlal eden veya yeni hedefi toleranstan çok aşan seçenekleri eler. Bunlar model tahminidir.

15 ve 120 dakika tahminlerinde boş ad varsa çeviriye dönülür. Özel adlar ve varlık kimlikleri korunur. HA'da ana varlık tercihi ayrıca açıksa sensörün ayarlarından bu tercihi kapatabilirsiniz.

## Gönüllü beta özeti

HA → Ayarlar → Araçlar → Eylemler → **Cosa · Beta özetini oluştur** (`cosa.beta_summary`). Öğrenme açıkken çalışır. Birden fazla Cosa varsa ilgili kurulumu seçin. Eylem yanıtındaki özeti inceleyin ve isterseniz yalnızca yanıtı özel kanaldan paylaşın. Eylem girdisini, tam HA tanılama dosyasını veya ekran görüntüsünü göndermeniz gerekmez.

Özet sürüm, model türü, veri ve döngü sayıları, son 24 saatin toplu konfor ve talep değerleri ile 30 ve 60 dakikalık hata istatistiklerini içerir. Kimlik, zaman damgası, ham sıcaklık, program, konum ve giriş bilgileri yer almaz. Kendiliğinden veri gönderilmez. Boş sonuçlar eksik ölçüm anlamına gelir. Bu özet tek başına enerji tasarrufunu kanıtlamaz.
