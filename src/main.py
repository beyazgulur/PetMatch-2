from __future__ import annotations

import random
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="PetMatch", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class Pet(BaseModel):
    id: int
    name: str
    species: str
    breed: str
    age: str
    gender: str = "Bilinmiyor"
    city: str
    temperament: str
    image: str
    matched: bool = False


class PetCreate(BaseModel):
    name: str = Field(min_length=1)
    species: str = Field(min_length=1)
    breed: str = "Melez"
    age: str = "1 Yaş"
    gender: str = "Bilinmiyor"
    city: str = "İstanbul"
    temperament: str = Field(min_length=1)
    image: str = "/static/images/hayvan-01.jpg"


CATEGORIES = [
    "Kedi",
    "Köpek",
    "Kuş",
    "Kemirgen",
    "Sürüngen",
    "Su Canlısı",
    "Eklembacaklı",
    "Diğer",
]

GENDERS = ["Dişi", "Erkek", "Bilinmiyor"]

CITIES = [
    "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara",
    "Antalya", "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman",
    "Bayburt", "Bilecik", "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa",
    "Çanakkale", "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Düzce", "Edirne",
    "Elazığ", "Erzincan", "Erzurum", "Eskişehir", "Gaziantep", "Giresun",
    "Gümüşhane", "Hakkari", "Hatay", "Iğdır", "Isparta", "İstanbul", "İzmir",
    "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri",
    "Kilis", "Kırıkkale", "Kırklareli", "Kırşehir", "Kocaeli", "Konya",
    "Kütahya", "Malatya", "Manisa", "Mardin", "Mersin", "Muğla", "Muş",
    "Nevşehir", "Niğde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun",
    "Şanlıurfa", "Siirt", "Sinop", "Sivas", "Şırnak", "Tekirdağ", "Tokat",
    "Trabzon", "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak",
]


pets: list[Pet] = [
    Pet(
        id=1,
        name="Boncuk",
        species="Kedi",
        breed="Tekir",
        age="2 Yaş",
        city="İstanbul",
        temperament="Sakin",
        image="/static/images/Boncuk.jpeg",
    ),
    Pet(
        id=2,
        name="Maya",
        species="Köpek",
        breed="Golden",
        age="3 Yaş",
        city="Ankara",
        temperament="Oyuncu",
        image="/static/images/Maya.jpeg",
    ),
    Pet(
        id=3,
        name="Karabaş",
        species="Köpek",
        breed="Kangal Melezi",
        age="2 Yaş",
        city="İzmir",
        temperament="Sadık",
        image="/static/images/kopek.jpg",
    ),
    Pet(
        id=4,
        name="Pamuk",
        species="Kedi",
        breed="Van Kedisi",
        age="1 Yaş",
        city="Bursa",
        temperament="Uysal",
        image="/static/images/hayvan-01.jpg",
    ),
]
next_id = 5

applications: list[dict[str, object]] = [
    {
        "id": 1,
        "pet_name": "Boncuk",
        "species": "Kedi",
        "city": "İstanbul",
        "date": "22.12.2026",
        "note": "Bahçeli evimde ona sıcak bir yuva açmak istiyorum.",
        "status": "Beklemede",
    },
    {
        "id": 2,
        "pet_name": "Maya",
        "species": "Köpek",
        "city": "Ankara",
        "date": "21.12.2026",
        "note": "Hafta sonları uzun yürüyüşler yapabiliriz.",
        "status": "Onaylandı",
    },
]


# Sağlık
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# Liste
@app.get("/api/pets", response_model=list[Pet])
def get_pets(
    species: str | None = None,
    city: str | None = None,
    gender: str | None = None,
    q: str | None = None,
) -> list[Pet]:
    result = pets
    if species and species.lower() != "tümü":
        result = [p for p in result if p.species.lower() == species.lower()]
    if city and city.lower() != "tümü":
        result = [p for p in result if p.city.lower() == city.lower()]
    if gender and gender.lower() != "tümü":
        result = [p for p in result if p.gender.lower() == gender.lower()]
    if q:
        term = q.strip().lower()
        result = [
            p
            for p in result
            if term in p.name.lower()
            or term in p.breed.lower()
            or term in p.city.lower()
            or term in p.temperament.lower()
        ]
    return result


# Ekle
@app.post("/api/pets", response_model=Pet, status_code=201)
def add_pet(payload: PetCreate) -> Pet:
    global next_id
    pet = Pet(id=next_id, **payload.model_dump())
    next_id += 1
    pets.append(pet)
    return pet


# Eşleştir
@app.post("/api/pets/{pet_id}/match", response_model=Pet)
def toggle_match(pet_id: int) -> Pet:
    for pet in pets:
        if pet.id == pet_id:
            pet.matched = not pet.matched
            return pet
    raise HTTPException(status_code=404, detail="Bulunamadı")


# Sil
@app.delete("/api/pets/{pet_id}", status_code=204)
def remove_pet(pet_id: int) -> None:
    for idx, pet in enumerate(pets):
        if pet.id == pet_id:
            pets.pop(idx)
            return
    raise HTTPException(status_code=404, detail="Bulunamadı")


PLANTS = [
    {"name": "Papatya", "icon": "🌼"},
    {"name": "Ayçiçeği", "icon": "🌻"},
    {"name": "Lale", "icon": "🌷"},
    {"name": "Kaktüs", "icon": "🌵"},
    {"name": "Yonca", "icon": "🍀"},
    {"name": "Fidan", "icon": "🌱"},
]


# Ana Sayfa
@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    matched_count = sum(1 for p in pets if p.matched)
    stats = {
        "total": len(pets),
        "matched": matched_count,
    }
    return templates.TemplateResponse(
        request,
        "home.html",
        {
            "title": "Ana Sayfa",
            "active": "home",
            "user": None,
            "account_days": 0,
            "plant": random.choice(PLANTS),
            "stats": stats,
            "featured": pets[:4],
        },
    )


# İlanlar
@app.get("/animals", response_class=HTMLResponse)
def animals_page(
    request: Request,
    species: str = "Tümü",
    city: str = "Tümü",
    gender: str = "Tümü",
    q: str = "",
) -> HTMLResponse:
    items = get_pets(species=species, city=city, gender=gender, q=q)
    return templates.TemplateResponse(
        request,
        "animals.html",
        {
            "title": "İlanlar",
            "active": "animals",
            "user": None,
            "items": items,
            "categories": CATEGORIES,
            "cities": CITIES,
            "genders": GENDERS,
            "species": species,
            "city": city,
            "gender": gender,
            "q": q,
        },
    )


# Başvurularım
@app.get("/applications", response_class=HTMLResponse)
def applications_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "applications.html",
        {
            "title": "Başvurularım",
            "active": "applications",
            "user": None,
            "items": applications,
        },
    )


# Başvuru İptal
@app.post("/applications/{app_id}/cancel")
def cancel_application(app_id: int) -> RedirectResponse:
    for idx, item in enumerate(applications):
        if item["id"] == app_id:
            applications.pop(idx)
            break
    return RedirectResponse(url="/applications", status_code=303)


# Hakkımızda
@app.get("/about", response_class=HTMLResponse)
def about_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "about.html",
        {
            "title": "Hakkımızda",
            "active": "about",
            "user": None,
        },
    )


balance = 0

SHOP_ITEMS = [
    {"id": 1, "name": "Deniz Yosunu", "icon": "🌿", "desc": "Akvaryum tabanı için yeşil yosun", "price": 50},
    {"id": 2, "name": "Mercan Kayası", "icon": "🪨", "desc": "Doğal görünümlü süs kayası", "price": 100},
    {"id": 3, "name": "Altın Balık Rengi", "icon": "🐠", "desc": "Balıkların rengini değiştirir", "price": 150},
    {"id": 4, "name": "Özel Yem", "icon": "✨", "desc": "Parlayan yem tanecikleri", "price": 80},
]


# Bağış
@app.get("/donate", response_class=HTMLResponse)
def donate_page(request: Request) -> HTMLResponse:
    matched_count = sum(1 for p in pets if p.matched)
    return templates.TemplateResponse(
        request,
        "donate.html",
        {
            "title": "Bağış",
            "active": "donate",
            "user": None,
            "fish_count": matched_count,
            "balance": balance,
        },
    )


# Bağış Ödeme
@app.get("/donate/pay", response_class=HTMLResponse)
def donate_pay_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "donate_pay.html",
        {"title": "Bağış Yap", "active": "donate", "user": None},
    )


@app.post("/donate/pay")
def donate_pay_submit(amount: int = Form(...)) -> RedirectResponse:
    global balance
    if amount > 0:
        balance += amount // 10
    return RedirectResponse(url="/donate", status_code=303)


# Mağaza
@app.get("/shop", response_class=HTMLResponse)
def shop_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "shop.html",
        {
            "title": "Süs Mağazası",
            "active": "donate",
            "user": None,
            "balance": balance,
            "shop_items": SHOP_ITEMS,
        },
    )
