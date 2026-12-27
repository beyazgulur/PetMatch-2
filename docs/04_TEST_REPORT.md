# Test ve Kalite Güvencesi Raporu

## Test Stratejisi
- `pytest` ve `FastAPI TestClient` kullanılarak tüm temel HTTP rotaları, filtreleme/arama, CRUD işlemleri, kimlik doğrulama akışı ve hata durumları (`404`) test edildi.
- `ruff` ile kod kalitesi ve stil kontrolleri otomatikleştirildi.

## Çalıştırma Komutları
```bash
ruff check src tests
python -m pytest -v
```

## Test Sonuçları
- **Toplam Test:** 11 test (`test_health`, `test_filter_and_search`, `test_create_match_and_delete`, `test_not_found`, `test_index`, `test_animals_page`, `test_applications_page`, `test_about_page`, `test_donate_page`, `test_auth_flow`, `test_animal_detail`)
- **Durum:** 11/11 PASSED, `ruff` hatasız.

## Bilinen Kısıtlar
- Veriler şu an bellek içi (`in-memory`) tutulmaktadır; canlıya alma öncesi kalıcı veritabanı (SQLite/PostgreSQL) eklenebilir.
