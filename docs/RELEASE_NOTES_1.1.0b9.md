# Cosa 1.1.0b9 · Gönüllü öğrenme betası

Bu pilotun amacı evin hedef sıcaklık aralığında kaldığı süreyi ve aynı dönemdeki ısıtma talebini birlikte incelemek. Adaptif özellik termostatınıza komut göndermez. Mevcut manuel kontroller ve kendi otomasyonlarınız çalışmaya devam eder. Gaz tasarrufu veya belirli bir tahmin doğruluğu vaat edilmez.

## Kurulum ve ilk kontrol

1. Mevcut Home Assistant yedeğinizi kontrol edin. Kurulu Cosa sürümünü not edin.
2. HACS'ta **COSA Smart Thermostat** deposunu açın. İlk kurulumda gerekirse özel depo olarak `https://github.com/ahamitd/cosa-homeassistant` adresini **Entegrasyon** türünde ekleyin. Sürüm menüsünden **v1.1.0b9** ön sürümünü seçin. Kurulumdan sonra uygun bir zamanda Home Assistant'ı yeniden başlatın.
3. İlk kurulumda Ayarlar → Cihazlar ve hizmetler → Entegrasyon ekle → COSA yolunu izleyin. Daha önce kurduysanız mevcut kaydı kullanın.
4. Cosa cihaz sayfasında **Adaptif ısıtma modu → Yalnız öğrenme** seçin. İlk kurulumda kapalı gelir. Programınızı, sıcaklıkları ve kombi ayarlarını değiştirmeyin. Turbo veya havalandırma denemesi gerekmez.
5. **Bağlantı** ve **Konfor için gözlenen süre** değerlerine bakın. İlk geçerli 5 dakikalık dilim için genellikle 5–10 dakika gerekir. Veri eksik olduğunda göstergeler bilinmeyen kalabilir. Gözlenen süre artmıyorsa öğrenme modunu, bağlantıyı ve oda, hedef, dış sıcaklık verilerini kontrol edin.

## Göstergeler nasıl okunur?

- **Konfor aralığında geçen süre** gözlenen zamanın yüzde kaçında sıcaklığın hedef çevresinde kaldığını gösterir. Örneğin 22 °C hedef ve ±0,2 °C toleransta 21,8–22,2 °C arası sayılır.
- **Isıtma talebi** aynı gözlem süresindeki talep dakikalarıdır. Bir günün tamamı gözlenmediyse diğer günlerle doğrudan karşılaştırmayın. Yakıt tüketimi için ayrıca sayaç gerekir.
- **Adaptif karar** 30 veya 60 dakika için mevcut sıcaklık kullanıldığını söylüyorsa sistem basit tahmini seçmiştir. Bu durumda oda ve tahmin değerleri aynı görünebilir. Öğrenme devam eder. 15 ve 120 dakikalık değerler bu karşılaştırmanın dışındadır.
- **Güven azaldı** tahminin yeterince iyi olmadığını veya dış sıcaklığın öğrenilen aralığı aştığını gösterebilir. **Adaptif kontrol hazır** bu betada kapalı kalır. Öneriler için yeterli veri, doğrulanmış model ve ilgili seçenekler gerekir.

## Gönüllü geri bildirim

7. ve 14. günlerde Ayarlar → Araçlar → Eylemler → **Beta özetini oluştur** (`cosa.beta_summary`) seçin. Birden fazla Cosa kurulumu varsa yalnızca katıldığınız kurulumu seçin. Eylemi çalıştırıp **yalnızca yanıtı** inceleyin ve isterseniz özel kanaldan paylaşın. Veriler otomatik gönderilmez.

Yanıt sürüm, model türü, sayımlar, konfor ve tahmin istatistiklerini içerir. İsterseniz ısıtma türünü ve konfor gözleminizi ekleyin. Şifre, anahtar, tam tanılama, ekran görüntüsü, ev adresi ve cihaz kimliği paylaşmayın. Sorun bildirirken hangi adımda ne beklediğinizi ve ne gördüğünüzü yazın.

**Ayrılmak için** adaptif modu Kapalı yapın. Bu işlem yeni öğrenmeyi durdurur ve mevcut kayıtları korur. Sürüm sorunu varsa HACS'tan önceki sürümünüzü seçip HA'yı yeniden başlatın. Gerekirse kurulum öncesi yedeğinizi kullanın.

## b9 teknik değişiklikleri

- Her tahmin süresi için aynı model ailesinden, koşulları eşleşen son 40 sonuç karşılaştırılır. En az 20 sonuç birikince ortalama mutlak hatası daha düşük olan yöntem seçilir. Eşitlikte mevcut sıcaklık kullanılır. Model arka planda sınanır ve tekrar daha iyi olduğunda geri dönebilir. Az veride önceki başlangıç yöntemi sürer.
- Özette `source` o anki yöntemi, `mae` yayımlanmış tahminlerin hatasını, `comparison_mae` ve `comparison_persistence_mae` aynı örneklerdeki model ve sabit sıcaklık hatalarını gösterir. Örtüşen tahminler bağımsız deneyler değildir. Saklama sınırı yedi gün ve toplam 400 tamamlanmış sonuçtur.
- Mod, profil veya hedef değişen aralıklar yeni karşılaştırmalara alınmaz. Eski bir sabit tahminin eksik model sonucu geriye dönük üretilmez. Kalibrasyon veya cihaz ayarları değiştiğinde eski koşullarda eğitilmiş model yeniden kullanılmaz.
