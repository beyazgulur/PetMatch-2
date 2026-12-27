# Ürün Gereksinim Dokümanı (PRD)

## Problem
Yuva bekleyen hayvanların sahiplendirme süreçleri dağınık platformlarda yürütülmekte, tür/konum bazlı arama ve başvuru takibi zorlaşmaktadır.

## Hedef Kitle
- Hayvan sahiplenmek isteyen bireyler ve aileler
- Yuva arayan hayvanlar için ilan paylaşan üyeler

## Kullanıcı Hikayeleri
- Bir ziyaretçi olarak, ilanları tür, şehir (81 il) ve cinsiyete göre filtrelemek istiyorum; böylece bana uygun dostu hızlıca bulabilirim.
- Bir üye olarak, ilanlara başvuru notuyla başvurmak ve başvurularımı takip/iptal etmek istiyorum.
- Bir üye olarak, profil fotoğrafımı seçmek ve akvaryum/bitki özellikleriyle platformda etkileşimde kalmak istiyorum.

## MVP Kapsamı
- Ana sayfa, ilan listeleme ve filtreleme (`/animals`)
- İlan detayı ve çoklu fotoğraf galerisi (`/animals/{id}`)
- Üye girişi, kayıt ve profil fotoğrafı yönetimi (`/login`, `/register`, `/profile`)
- Başvuru oluşturma ve iptal etme (`/applications`)
- İnteraktif akvaryum (`/donate`) ve Hakkımızda (`/about`)

## Kapsam Dışı
- Gerçek ödeme/bağış altyapısı
- Gerçek zamanlı sohbet sistemi
