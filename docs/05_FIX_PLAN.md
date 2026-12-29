# Yerel düzeltme planı

1. Oturumları rastgele, süreli ve sunucuda doğrulanan kimliklerle değiştir. Parolaları tuzlu scrypt ile özetle. Çerez ve istek kaynağı kontrollerini uygula.
2. İlan, başvuru, mesaj ve kullanıcı verilerini SQLite üzerinde sakla. Sahiplik, durum geçişleri ve mükerrer başvuru kontrollerini sunucuda uygula.
3. Görsel yüklemelerini boyut ve biçim açısından doğrula. Yeniden kodlayarak güvenli adlarla sakla. Şikâyet eklerini yalnızca yöneticiye aç.
4. Profil ve akvaryum yollarını, varsayılan görseli ve yapılandırmayı düzelt. Eski veriyi taşımak için yerel araç ekle.
5. Yetki, oturum, kalıcılık, yükleme ve hata senaryolarını otomatik testlerle doğrula. Belgeleri ve Docker ayarlarını güncelle.
6. Yerel test ve lint sonuçlarını kaydet, gizli verileri paket dışında bırak ve yeni ZIP oluştur.

Bu çalışma yalnızca indirilen arşivin yerel kopyasına uygulanır. Uzak depoya gönderim yapılmaz. Canlı adres, demo videosu ve CI bağlantısı yerelden yayımlanamaz.

## Yerel doğrulama

- Oturum, CSRF, sahiplik, durum geçişleri ve mükerrer başvuru kontrolleri eklendi.
- SQLite kalıcılığı, güvenli görsel yükleme ve özel şikâyet ekleri uygulandı.
- Akvaryum yolu, profil çözümleme, varsayılan görsel ve yapılandırma düzeltildi.
- 15 test ve Ruff başarılı. Uvicorn HTTP kontrolleri başarılı.
- İlan yönetimi, mağaza görsel etkileri, örnek sahiplendirme kayıtları, Türkçe arama ve hesap kurtarma eklendi.
- Yedekleme ve Render ortam ayarları docs/06_DEPLOYMENT.md içinde açıklandı.
- Docker daemon erişilemedi. Docker build ve uzak CI çalıştırılmadı.
- Canlı dağıtım ve demo videosu bu yerel çalışma kapsamında oluşturulmadı.
