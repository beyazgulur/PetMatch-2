# PetMatch

- Mevcut Render hizmeti [PetMatch](https://petmatch-2.onrender.com) ve [sağlık adresi](https://petmatch-2.onrender.com/health). Yeni sürümün dağıtımı ayrıca doğrulanmalıdır.
- Başarılı [main CI koşusu](https://github.com/beyazgulur/PetMatch-2/actions/runs/52626024857).

Hayvan ilanlarını filtreleme, sahiplendirme başvurusu, profil, sohbet ve akvaryum özellikleri sunan FastAPI uygulaması. Bu arşiv yerel düzeltme sürümüdür.

## Yerelde çalıştırma

Python 3.12 ile proje kökünde aşağıdaki komutları çalıştırın.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn src.main:app --reload
```

Tarayıcıda http://127.0.0.1:8000 adresini açın. İlk çalıştırmada veri tabanı ve örnek ilanlar oluşturulur. Yeni hesapları kayıt ekranından açabilirsiniz. Örnek ilan sahipleri varsayılan olarak girişe kapalıdır.

## Örnek hesap ve yönetici

Yerel test için mevcut bir örnek hesabın şifresini belirleyin. Komut şifreyi etkileşimli alır ve eski oturumları kapatır.

```powershell
python -m src.manage set-password --email lucy@petmatch.com
```

Yönetici erişimi için önceden oluşturulmuş güvenilir bir hesabın adresini ADMIN_EMAIL ortam değişkenine yazın ve o hesabın şifresini belirleyin. Örneğin aşağıdaki ayar yalnızca yerel kullanım içindir.

```powershell
$env:ADMIN_EMAIL="lupi@petmatch.com"
python -m src.manage set-password --email lupi@petmatch.com
```

Ortam değişkenlerini sunucuyu başlatmadan önce ayarlayın. Uygulama .env dosyasını kendiliğinden yüklemez. Docker Compose kökteki .env dosyasını değişken yerleştirmesi için okuyabilir. .env.example şablonunu kullanabilirsiniz. DEMO_PASSWORD yalnızca ilk oluşturulmada ve tüm örnek hesaplarda aynı parolayı etkinleştirir. Canlı ortamda kullanmayın.

## Docker

```bash
docker compose up --build
```

Veriler petmatch_data adlı volume içinde tutulur. Volume silinirse veriler kaybolur. Canlı dağıtımda HTTPS, COOKIE_SECURE=true ve PUBLIC_ORIGIN=https://alan-adiniz ayarlarını kullanın. Kalıcı disk ve düzenli yedekleme sağlayın.

## Testler

```bash
ruff check src tests
python -m pytest -v
```

Testler geçici veri tabanı kullanır. CI yapılandırması lint, test, Docker build ve sağlık kontrolünü içerir.

## Eski veriler

Eski arşivdeki petmatch.db ve yüklemeler güvenlik nedeniyle bu pakete alınmadı. Orijinal arşivi saklayın. Gerekirse kullanıcıları salt okunur eski dosyadan aktarın.

```powershell
python -m src.manage import-legacy-users --source C:\path\to\petmatch.db
```

Mevcut hesaplar ve ad çakışmaları atlanır. Aktarılan kullanıcıların şifreleri kapalıdır. Her hesap için set-password ile yeni şifre belirleyin. Eski oturumlar, mesajlar, raporlar ve yüklemeler otomatik aktarılmaz. Bunları gerekiyorsa kontrollü biçimde ayrıca inceleyin. Eski sürümün bellekteki başvuruları arşivden geri getirilemez.

## Yayın durumu
Dağıtım ayarları ve veri taşıma adımları docs/06_DEPLOYMENT.md dosyasındadır. Canlı adres ve CI koşusu doğrulandıktan sonra SUBMISSION.json güncellenmelidir. Gerçek demo videosu ayrıca hazırlanmalıdır.

## İlan ve hesap yönetimi

Giriş yaptıktan sonra İlan Ver ile fotoğraflı ilan oluşturabilirsiniz. İlan sahibi açık ilanını detay ekranından düzenleyebilir. Mağazada alınan ürünleri etkinleştirerek akvaryumda kullanabilirsiniz.

E-posta doğrulama ve şifre sıfırlama için SMTP ve PUBLIC_ORIGIN ayarları gerekir. Canlı ortamda REQUIRE_EMAIL_VERIFICATION=true kullanın. Yerel geliştirmede SMTP yoksa kayıt doğrudan girişe izin verir. Yapılandırma ve yedekleme ayrıntıları dağıtım belgesindedir.

## Belgeler

PRD ve mimari belgeleri docs klasöründedir. Yerel düzeltme planı docs/05_FIX_PLAN.md dosyasındadır.
