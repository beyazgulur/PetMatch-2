# Sistem Mimarisi

## Sistem Mimarisi

```mermaid
graph LR
    Browser[Tarayıcı] --> App[FastAPI ve Jinja2]
    App --> Session[Oturum ve yetki kontrolü]
    Session --> DB[(SQLite)]
    App --> Media[Özel medya dizini]
    App --> Static[Statik dosyalar]
```

## Veritabanı Şeması (ERD)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : opens
    USERS ||--o{ PETS : owns
    USERS ||--o{ PETS : adopts
    USERS ||--o{ APPLICATIONS : submits
    PETS ||--o{ APPLICATIONS : receives
    APPLICATIONS ||--o{ MESSAGES : contains
    USERS ||--o{ MESSAGES : sends
    USERS ||--o{ REPORTS : files
    USERS ||--o{ REPORTS : receives
    USERS ||--o{ PURCHASES : buys
    USERS {
        string email PK
        string password_hash
        string full_name
    }
    PETS {
        int id PK
        string owner_email FK
        string adopter_email FK
    }
    APPLICATIONS {
        int id PK
        int pet_id FK
        string applicant_email FK
        string status
    }
```

## API Özeti

- GET /health veri tabanı erişimini denetler.
- GET /animals ve GET /api/pets ilanları listeler.
- POST /api/pets, DELETE /api/pets/{id} ilan sahibinin yetkisini gerektirir.
- POST /animals/{id}/apply başvuru oluşturur.
- POST /applications/{id}/approve, /reject ve /adopt ilan sahibine açıktır.
- POST /applications/{id}/cancel başvuru sahibine açıktır.
- GET ve POST /applications/{id}/chat yalnızca ilgili taraflara açıktır.
- POST /login, /register ve /logout oturumu yönetir.
- POST /profile/avatar görseli doğrular ve yeniden kodlar.
- GET /aquarium ve /donate aynı akvaryum ekranını açar.

## Mimari Kararlar (ADR)

### ADR-01 FastAPI ve Jinja2
Tek sunucudan HTML ve JSON sunmak için kullanılır. Ayrı frontend derleme adımı gerekmez.

### ADR-02 SQLite ve sunucu oturumları
Başvuru ve ilanları kalıcı tutmak için SQLite seçildi. Rastgele oturum belirteçlerinin yalnızca özeti saklanır. Çok sunuculu dağıtımda paylaşılan bir veritabanına geçiş gerekir.

### ADR-03 Dosya yükleme
Görseller boyut ve biçim kontrolünden sonra JPEG olarak yeniden kodlanır. Şikâyet ekleri yalnızca yönetici uç noktasından sunulur.
