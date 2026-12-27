# Yapay Zeka Kullanım ve Hata Günlüğü

## Kullanılan YZ Araçları
- **Antigravity / VS Code:** Proje iskeletinin oluşturulması, FastAPI rotalarının ve Jinja2 arayüzlerinin geliştirilmesi, `pytest` testlerinin yazılması.

## Başarılı Prompt Örnekleri
1. *"Yeşil, beyaz ve kahve tonlarını kullanarak hayvan ayak izleri desenli arka plan ve kart tasarımı oluştur."* → Tüm CSS değişkenleri ve arka plan SVG deseni tek seferde uyumlu hale getirildi.
2. *"Akvaryumun sağ alt köşesine düzenleme butonu ekle, basınca 5 bölge açılsın ve altta 4 seçenek çıksın."* → HTML5 Canvas ve etkileşimli düzenleme modu hatasız çalıştı.

## YZ Hataları ve İnsan Müdahalesi
- **Vaka:** Pinterest linklerinden görsel indirilirken ilk denemede sayfa içindeki genel ikonlar/renkler indirildi ve görseller tarayıcıda görünmedi.
- **Çözüm:** `og:image` meta etiketi üzerinden gerçek görsel URL'leri çekilerek yerel `src/static/images/` klasörüne indirildi ve doğrulandı.
- **Vaka:** `get_current_user` dönüş değeri 2 elemandan 3 elemana (`avatar` dahil) çıkarıldığında `/login` ve `/register` rotalarında `ValueError` oluştu.
- **Çözüm:** Eksik kalan `unpack` satırları güncellenip `pytest` ile doğrulandı.
