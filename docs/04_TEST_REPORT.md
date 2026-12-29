# Test ve Kalite Güvencesi

## Test Stratejisi

Pytest ve FastAPI TestClient ile sayfa yanıtları, filtreleme, oturum, CSRF, başvuru sahipliği, sohbet, durum geçişi, yükleme, rapor erişimi ve puan işlemleri kontrol edilir. Her test ayrı SQLite dosyası kullanır.

## Çalıştırma Komutları

```bash
ruff check src tests
python -m pytest -v
docker compose up --build
```

## Test Sonuçları

Yerel Windows ve Python 3.14.7 ortamında 10 test geçti. Ruff başarılı. TestClient bağımlılığı bir kullanımdan kaldırma uyarısı verdi. Ayrı Uvicorn sürecinde /health, ana sayfa, ilanlar, ilan detayı, akvaryum ve kayıt sayfaları HTTP 200 döndürdü. Ayrı süreçte başvuru kalıcılığı test edildi. CI Python 3.12 üzerinde yeniden çalıştırılmak üzere yapılandırıldı.

Yeni sürümde 15 test, Ruff, ilan sahipliği, görsel yükleme, mağaza ekipmanı, Türkçe arama, sağlık kontrolü, hesap doğrulama ve yedekleme testleri yerel olarak başarılıdır. SMTP testte taklit edilmiştir.

## Bilinen Kısıtlar

Docker daemon yerel inceleme sırasında erişilebilir değildi. Docker build ve canlı dağıtım doğrulanamadı. Tarayıcıdaki tüm animasyonlar elle doğrulanmadı. Gerçek ödeme yapılmaz. SQLite tek sunuculu kullanım için tasarlandı.
