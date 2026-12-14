# Cosa 1.1.0b7 · Yerel ısıtma tahminleri

Bu beta yalnız öğrenme ve öneri için tasarlandı. Cosa'nın haftalık programı, sıcaklık profilleri ve kombi ayarları korunur. Otomatik cihaz komutları kapalıdır.

## Home Assistant’ta ne görürüm?

1. HACS üzerinden betayı güncelleyin ve Home Assistant'ı yeniden başlatın. Mevcut öğrenme seçimi ve tamamlanmış ölçümler korunur. Yeni kurulumda öğrenme isteğe bağlıdır.
2. Model türü sensörünün `regulation_preview` niteliği, ısı kaybı katsayısı belirlenebildiğinde ve hava verisi ile eşikler mevcut olduğunda iki saatlik PID ve histerezis simülasyonlarını gösterir. Geçici hız modeli bu karşılaştırmayı üretmez.
3. 30 ve 60 dakikalık hata sensörlerinde `candidate_samples`, `candidate_mae` ve `candidate_persistence_mae` aynı koşullarda sınanmış model ve sabit sıcaklık tahminini gösterir. Düşük hata daha iyidir. `fallback_samples` sabit sıcaklık tahmininin yayımlandığı örnekleri sayar. Eski kayıtlarda saklanmayan tahminler geriye dönük üretilmez.
4. Ön ısıtma ve erken durdurma için entegrasyon seçeneklerinden ilgili öneriyi etkinleştirin ve yerel plan girin. Örneğin pazartesi için iki ayrı satır kullanabilirsiniz.

```text
0 07:30 home
0 08:30 away
```

Saatler HA'nın yerel saatidir. Profil hedefleri Cosa'dan okunur. Bu örnek cihazın haftalık programına yazılmaz. Plan yoksa geçiş saati tahmin edilmez. Hedef düşerken ısıtma sürüyorsa ve simülasyon konfor aralığında kalıyorsa erken durdurma zamanı gösterilir. Koşullar sağlanmadığında zaman sensörü boş kalır.

## Tasarım ve doğrulama

[Netatmo Auto-Adapt](https://helpcenter.netatmo.com/hc/en-us/articles/5603983602194-Auto-Adapt-is-not-working-properly-What-should-I-do) dış hava ve bina özelliklerini kullanıyor. [Öğrenme süresi](https://helpcenter.netatmo.com/hc/en-us/articles/360017929140-How-to-improve-Heating-Prediction-Auto-Adapt-with-the-Netatmo-Weather-Station) aktif ısıtma koşullarına bağlı. Burada takvim süresine ek olarak veri çeşitliliği ve gerçek tahmin başarısı aranıyor. Hava verisi yalnız Cosa'dan geliyor. Isıtma tesisatı tipi otomatik varsayılmıyor.

[Netatmo PID açıklaması](https://helpcenter.netatmo.com/hc/en-us/articles/360021262251-How-do-smart-heating-algorithms-work) bazı koşullarda daha sık açma kapama olabileceğini belirtiyor. Bu projedeki bağımsız PID simülasyonu tahmini ısı kaybını, sıcaklık hatasını, sınırlandırılmış integral düzeltmesini ve filtrelenmiş sıcaklık değişim hızını kullanıyor. Aynı başlangıç koşulunda iki algoritma için aşım, ortalama mutlak hedef sapması, konfor dışında geçirilen dakika, ısı talebi süresi ve başlangıç sayısı karşılaştırılıyor. Her iki senaryodaki 10 dakika bekleme simülasyon varsayımıdır. Cihaza uygulanmaz. Sabit ±0,1 °C hassasiyet veya yakıt tasarrufu garantisi yoktur.

Gerçek model hazırlığı için en az 7 ölçüm günü, 20 döngü, 4 °C dış sıcaklık aralığı, sınırda olmayan RC modeli ve zaman sıralı doğrulama gerekir. İleriye dönük her ufukta en az 20 koşulu eşleşen yayımlanmış model tahmini gerekir. Hata 30 dakikada en fazla 0,20 °C ve 60 dakikada en fazla 0,30 °C olmalı, her iki ufukta da sabit sıcaklık tahminini geçmelidir. Örtüşen tahminler bağımsız deney sayılmaz. Model hazır olsa bile bu sürüm cihazı yönetmez.

[Cosa v5 kılavuzu](https://web-files.nuvia.com.tr/Cosa_v5_230V_Kurulum_Kullanim_Kilavuzu.pdf) süre modunu sıcaklık hedefinden bağımsız tanımlar. Tanılamadaki `timer_readback` kesintisiz gözlem sırasında süre sonu mod, profil ve hedef eşleşmesini izler. Eşleşme bir zamanlama gözlemidir. İnternet veya HA kapalıyken cihazın kendi başına dönebildiği sonucunu vermez. Geçici hedef ve bitiş süresi birlikte doğrulanmadan, manuel müdahale önceliği ve bağlantı kaybı sınanmadan aktif kontrol açılmaz.
