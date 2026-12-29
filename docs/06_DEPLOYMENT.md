# Render ve işletim

Render web hizmetinde Docker runtime, health check yolu olarak /health ve tek sunucu kullanın. Docker giriş noktası PORT değerini dinler.

## Ortam

- PUBLIC_ORIGIN=https://petmatch-2.onrender.com
- COOKIE_SECURE=true
- ADMIN_EMAIL=mevcut güvenilir yönetici hesabının e-posta adresi
- DATABASE_PATH=/var/data/petmatch.sqlite3
- BACKUP_DIR=/var/data/backups
- REQUIRE_EMAIL_VERIFICATION=true
- SMTP_HOST, SMTP_PORT, SMTP_FROM, SMTP_USER ve SMTP_PASSWORD değerlerini sağlayıcınızın bilgileriyle Render gizli ortam ayarlarında tanımlayın.

Kalıcı disk bağlama yolu /var/data olmalıdır. Render kalıcı diskleri ücretli hizmet gerektirir. Mevcut hizmetin planını kontrol edin. Ücretli plana geçiş için ayrıca hesap sahibinin kararına ihtiyaç vardır.

SMTP ayarları yoksa yerel geliştirmede kayıt doğrulamasız çalışır. Canlı ortamda REQUIRE_EMAIL_VERIFICATION=true eksik ayarlarla başlangıcı durdurur. Gerçek e-posta hizmeti kurulmadan şifre kurtarma ve yeni adres doğrulama teslim edilmiş sayılmaz.

## Veri ve yedekler

Dağıtımdan önce eski hizmetin verilerini ve yüklemelerini yedekleyin. Eski sürümün geçici diskindeki veriler yeni konteynere kendiliğinden taşınmaz. Eski petmatch.db kullanıcılarını kontrollü olarak python -m src.manage import-legacy-users --source <dosya> ile aktarabilirsiniz. Eski başvurular bellekte tutulmuşsa geri getirilemez.

BACKUP_DIR tanımlandığında uygulama açılışta ve her 24 saatte SQLite anlık görüntüsü ile yüklemeleri ZIP olarak yedekler. Elle çalıştırmak için python -m src.backup kullanın. Yedekler kişisel veri içerir. Erişimi sınırlayın, düzenli olarak ayrı güvenli depoya kopyalayın ve disk kapasitesini izleyin. Aynı diskteki yedek disk kaybına karşı korumaz.

Geri yükleme için hizmeti durdurun, mevcut verinin bir kopyasını alın, ZIP içindeki petmatch.sqlite3 ve uploads dizinini DATABASE_PATH dosyasının üst dizinine çıkarın. Dosya sahipliğini ve /health yanıtını kontrol ederek hizmeti başlatın.

## Yönetici

Lupi örnek hesabını Render Free üzerinde açmak için Environment bölümünde
`ADMIN_EMAIL=lupi@petmatch.com` ve `LUPI_BOOTSTRAP_PASSWORD` değerlerini tanımlayın.
İkinci değere en az 12 karakterlik benzersiz, gizli bir şifre yazın. Dağıtımın
ardından Lupi e-postası ve bu şifreyle giriş yapın. Başlangıç ayarı yalnızca
şifresi `!disabled` olan Lupi hesabını açar ve mevcut şifreyi değiştirmez.
Kalıcı veritabanı kullanıyorsanız giriş doğrulandıktan sonra başlangıç şifresini
ortamdan kaldırın. Geçici diskte yeniden başlatma verileri sileceğinden bu ayarı
kaldırmak Lupi’yi tekrar kapatabilir. Kalıcı depolama sağlayın ve şifreyi değiştirin.
Şifreyi GitHub’a veya sohbet mesajlarına yazmayın.

ADMIN_EMAIL yalnızca mevcut hesaba yetki verir. İlk örnek hesaplar girişe kapalıdır. Güvenilir hesap için hizmet ortamında python -m src.manage set-password --email <adres> komutuyla etkileşimli parola belirleyin. Parolaları depoya eklemeyin.

## Teslim

Başarılı PR ve main CI koşusunu doğrulayın. Yeni dağıtımın /openapi.json sürümünü ve /health yanıtını kontrol edin. Canlı URL, doğrudan başarılı Actions koşusu ve gerçek 3–5 dakikalık demo videosunun zamanlarını SUBMISSION.json dosyasına ekleyin. Video oluşturulmadan örnek bağlantı kullanmayın.
