# PetMatch - Evcil Hayvan Sahiplendirme Platformu

## Proje Özeti
PetMatch, yuva bekleyen hayvanları güvenilir ailelerle buluşturan, tür/şehir/cinsiyet filtrelemeli, kullanıcı profilli, bitki gelişim ve interaktif akvaryum özelliklerine sahip bir web uygulamasıdır.

## Özellikler
- **Ana Sayfa:** Öne çıkan ilanlar, arama ve hesap yaşına göre büyüyen bitki (tohum → fide → ağaç).
- **İlanlar (`/animals`):** 81 il, 8 hayvan türü ve cinsiyet filtrelemesi.
- **İlan Detayı (`/animals/{id}`):** Çoklu fotoğraf galerisi, aşı/kısırlaştırılma durumu, ilan sahibi profili ve başvuru formu.
- **Başvurularım (`/applications`):** Giriş yapan kullanıcıların başvurularını takip ve iptal edebilmesi.
- **Akvaryum (`/donate`):** Sürükle-bırak yemleme ve düzenlenebilir akvaryum süsleri.
- **Profil (`/profile`):** Bilgisayardan veya hazır görsellerden profil fotoğrafı seçimi.

## Kurulum ve Çalıştırma
```bash
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn src.main:app --reload
```

## Docker ile Çalıştırma
```bash
docker build -t petmatch .
docker run -p 8000:8000 petmatch
```

## Test ve Linter
```bash
ruff check src tests
python -m pytest -v
```
