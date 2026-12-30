# Sistem Mimarisi ve Tasarım

## Sistem Mimarisi
```mermaid
graph LR
    Client[Tarayıcı] --> FastAPI[FastAPI Backend + Jinja2]
    FastAPI --> Static[Statik Görseller & CSS/JS]
    FastAPI --> Store[Uygulama Veri Katmanı]
```

## API Özeti
- `GET /health` - Sistem durumu kontrolü (`{"status": "ok"}`)
- `GET /` - Ana sayfa
- `GET /animals` - Tür, 81 il, cinsiyet ve arama filtreli ilan listesi
- `GET /animals/{pet_id}` - İlan detayı ve galeri
- `POST /animals/{pet_id}/apply` - Sahiplenme başvurusu
- `GET /applications` - Başvurularım
- `POST /login`, `POST /register`, `GET /logout` - Kimlik doğrulama
- `GET /profile`, `POST /profile/avatar`, `POST /profile/preset` - Profil yönetimi
- `GET /aquarium` - İnteraktif akvaryum
- `GET /api/pets`, `POST /api/pets`, `DELETE /api/pets/{pet_id}` - JSON API

## Mimari Kararlar (ADR)
### ADR-01: FastAPI + Jinja2 Şablonları
- **Bağlam:** Hızlı geliştirme, tek sunucudan hem API hem HTML sunumu.
- **Karar:** FastAPI ile Jinja2 şablonları ve statik dosyalar birlikte sunuldu.
- **Gerekçe:** Docker ve CI/CD kurulumu sadeleşir, harici build adımı gerekmez.

### ADR-02: Çerez (Cookie) Tabanlı Oturum
- **Bağlam:** Sayfalar arası giriş durumunun korunması.
- **Karar:** `httponly` `petmatch_user` çerezi kullanıldı.
- **Gerekçe:** Tüm sayfalarda tutarlı oturum kontrolü sağlar.

## Veritabanı Şeması (ERD)
```mermaid
erDiagram
    USERS ||--o{ APPLICATIONS : "başvurur"
    USERS ||--o{ REPORTS : "şikayet eder"
    APPLICATIONS ||--o{ MESSAGES : "içerir"

    USERS {
        text email PK
        text full_name
        text password
        int days
        text city
        text avatar
        int tank_light
        text tank_decor
    }
    APPLICATIONS {
        int id PK
        text user_email FK
        int pet_id
        text pet_name
        text species
        text status
        int chat_closed
    }
    MESSAGES {
        int id PK
        int app_id FK
        text sender
        text text
        text created_at
    }
    REPORTS {
        int id PK
        text reporter
        text reported
        text reason
        text image
        text created_at
    }
```
> Not: Aktif ilanlar ve anlık başvuru akışı bellek içi veri katmanında da işlenmekte olup, kullanıcılar, mesajlar ve raporlar kalıcı olarak SQLite (`petmatch.db`) üzerinde saklanmaktadır.
