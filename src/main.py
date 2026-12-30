from __future__ import annotations

import hashlib
import hmac
import json
import os
import random
import secrets
import smtplib
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from src.db import get_conn, init_db

BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR.parent / ".env"
if ENV_PATH.exists():
    for _line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

init_db()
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
    vaccinated: str = "Aşılı"
    neutered: str = "Kısırlaştırılmış"
    owner: str = "PetMatch Üyesi"
    owner_email: str = ""
    adopter: str | None = None
    image: str
    images: list[str] = []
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
        name="Kara Kedi",
        species="Kedi",
        breed="Tekir",
        age="4 Aylık",
        gender="Erkek",
        city="İstanbul",
        temperament="Meraklı",
        vaccinated="Aşılı",
        neutered="Kısırlaştırılmamış",
        owner="Lucy Green",
        image="/static/images/pet-1-1.jpg",
        images=["/static/images/pet-1-1.jpg", "/static/images/pet-1-2.jpg"],
    ),
    Pet(
        id=2,
        name="Cıb Cıb",
        species="Su Canlısı",
        breed="Beta Balığı",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="İstanbul",
        temperament="Neşeli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Lucy Green",
        image="/static/images/pet-2-1.jpg",
    ),
    Pet(
        id=3,
        name="Rollie",
        species="Köpek",
        breed="Golden Retriever",
        age="2 Yaş",
        gender="Erkek",
        city="İzmir",
        temperament="Oyuncu",
        vaccinated="Aşılı",
        neutered="Kısırlaştırılmış",
        owner="Daniel Horstel",
        image="/static/images/pet-3-1.jpg",
        images=["/static/images/pet-3-1.jpg", "/static/images/pet-3-2.jpg"],
    ),
    Pet(
        id=4,
        name="Diken",
        species="Kemirgen",
        breed="Kirpi",
        age="1 Yaş",
        gender="Erkek",
        city="Ankara",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Hasan Güzeloğlu",
        image="/static/images/pet-4-1.jpg",
    ),
    Pet(
        id=5,
        name="Maviş",
        species="Kuş",
        breed="Muhabbet Kuşu",
        age="1 Yaş",
        gender="Erkek",
        city="Ankara",
        temperament="Sosyal",
        vaccinated="Yok",
        neutered="Yok",
        owner="Hasan Güzeloğlu",
        image="/static/images/pet-5-1.jpg",
    ),
    Pet(
        id=6,
        name="Kapiş",
        species="Sürüngen",
        breed="Kaplumbağa",
        age="2 Yaş",
        gender="Bilinmiyor",
        city="Ankara",
        temperament="Uysal",
        vaccinated="Yok",
        neutered="Yok",
        owner="Hasan Güzeloğlu",
        image="/static/images/pet-6-1.jpg",
    ),
    Pet(
        id=7,
        name="Paşa",
        species="Kuş",
        breed="Sultan Papağanı",
        age="2 Yaş",
        gender="Erkek",
        city="Eskişehir",
        temperament="Neşeli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Melda Güz",
        image="/static/images/pet-7-1.jpg",
        images=["/static/images/pet-7-1.jpg", "/static/images/pet-7-2.jpg"],
    ),
    Pet(
        id=8,
        name="Koko",
        species="Sürüngen",
        breed="Geko",
        age="2 Yaş",
        gender="Dişi",
        city="Eskişehir",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Melda Güz",
        image="/static/images/pet-8-1.jpg",
    ),
    Pet(
        id=9,
        name="Tutu",
        species="Sürüngen",
        breed="Yılan",
        age="1 Yaş",
        gender="Erkek",
        city="Malatya",
        temperament="Oyuncu",
        vaccinated="Yok",
        neutered="Yok",
        owner="Selim Akkaya",
        image="/static/images/pet-9-1.jpg",
    ),
    Pet(
        id=10,
        name="Kınalı",
        species="Diğer",
        breed="Kuzu",
        age="4 Aylık",
        gender="Dişi",
        city="Sinop",
        temperament="Uysal",
        vaccinated="Aşılı",
        neutered="Yok",
        owner="Osman Batmaz",
        image="/static/images/pet-10-1.jpg",
        images=["/static/images/pet-10-1.jpg", "/static/images/pet-10-2.jpg"],
    ),
    Pet(
        id=11,
        name="Osman",
        species="Diğer",
        breed="Gelincik",
        age="1 Yaş",
        gender="Erkek",
        city="Sinop",
        temperament="Hareketli",
        vaccinated="Aşılı",
        neutered="Yok",
        owner="Osman Batmaz",
        image="/static/images/pet-11-1.jpg",
    ),
    Pet(
        id=12,
        name="Mimi",
        species="Sürüngen",
        breed="Yılan",
        age="1 Yaş",
        gender="Dişi",
        city="Rize",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Aleksandr Kuznetsov",
        image="/static/images/pet-12-1.jpg",
    ),
    Pet(
        id=13,
        name="Sinco",
        species="Kemirgen",
        breed="Sincap",
        age="1 Yaş",
        gender="Erkek",
        city="Rize",
        temperament="Oyuncu",
        vaccinated="Yok",
        neutered="Yok",
        owner="Aleksandr Kuznetsov",
        image="/static/images/pet-13-1.jpg",
        images=[
            "/static/images/pet-13-1.jpg",
            "/static/images/pet-13-2.jpg",
            "/static/images/pet-13-3.jpg",
        ],
    ),
    Pet(
        id=14,
        name="Tofi",
        species="Kemirgen",
        breed="Tavşan",
        age="1 Yaş",
        gender="Dişi",
        city="Samsun",
        temperament="Sakin",
        vaccinated="Aşılı",
        neutered="Yok",
        owner="Şevval Aksoy",
        image="/static/images/pet-14-1.jpg",
    ),
    Pet(
        id=15,
        name="Tosi ve Tori",
        species="Sürüngen",
        breed="Kaplumbağa",
        age="2 Yaş",
        gender="Bilinmiyor",
        city="Samsun",
        temperament="Uysal",
        vaccinated="Yok",
        neutered="Yok",
        owner="Şevval Aksoy",
        image="/static/images/pet-15-1.jpg",
    ),
    Pet(
        id=16,
        name="Daki Dak",
        species="Kuş",
        breed="Ördek",
        age="1 Yaş",
        gender="Erkek",
        city="Samsun",
        temperament="Neşeli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Şevval Aksoy",
        image="/static/images/pet-16-1.jpg",
    ),
    Pet(
        id=17,
        name="Huysuz",
        species="Köpek",
        breed="Husky",
        age="2 Yaş",
        gender="Erkek",
        city="Ardahan",
        temperament="Enerjik",
        vaccinated="Aşılı",
        neutered="Kısırlaştırılmış",
        owner="Yiğit Ali Güngörmez",
        image="/static/images/pet-17-1.jpg",
        images=["/static/images/pet-17-1.jpg", "/static/images/pet-17-2.jpg"],
    ),
    Pet(
        id=18,
        name="Darwin",
        species="Su Canlısı",
        breed="Japon Balığı",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="Ardahan",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Yiğit Ali Güngörmez",
        image="/static/images/pet-18-1.jpg",
    ),
    Pet(
        id=19,
        name="Ela ve Bela",
        species="Kuş",
        breed="Hint Bülbülü",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="Kayseri",
        temperament="Neşeli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Melike Sönmez",
        image="/static/images/pet-19-1.jpg",
        images=["/static/images/pet-19-1.jpg", "/static/images/pet-19-2.jpg"],
    ),
    Pet(
        id=20,
        name="Kubik",
        species="Sürüngen",
        breed="Kurbağa",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="Aydın",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Ada Kaymaz",
        image="/static/images/pet-20-1.jpg",
    ),
    Pet(
        id=21,
        name="Böcük",
        species="Eklembacaklı",
        breed="Tarantula",
        age="1 Yaş",
        gender="Dişi",
        city="Aydın",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Ada Kaymaz",
        image="/static/images/pet-21-1.jpg",
        images=["/static/images/pet-21-1.jpg", "/static/images/pet-21-2.jpg"],
    ),
    Pet(
        id=22,
        name="Yosun",
        species="Su Canlısı",
        breed="Yengeç",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="Aydın",
        temperament="Hareketli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Ada Kaymaz",
        image="/static/images/pet-22-1.jpg",
    ),
    Pet(
        id=23,
        name="Pembik",
        species="Su Canlısı",
        breed="Aksolotl",
        age="1 Yaş",
        gender="Dişi",
        city="İstanbul",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Lucy Green",
        adopter="Semih Şanlıkılıç",
        image="/static/images/pet-23-1.jpg",
        matched=True,
    ),
    Pet(
        id=24,
        name="Dünya",
        species="Su Canlısı",
        breed="Yengeç",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="İzmir",
        temperament="Hareketli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Daniel Horstel",
        adopter="Selma Hür",
        image="/static/images/pet-24-1.jpg",
        matched=True,
    ),
    Pet(
        id=25,
        name="Renk",
        species="Sürüngen",
        breed="Bukalemun",
        age="1 Yaş",
        gender="Erkek",
        city="İzmir",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Daniel Horstel",
        adopter="Selma Hür",
        image="/static/images/pet-25-1.jpg",
        matched=True,
    ),
    Pet(
        id=26,
        name="Pamuk",
        species="Diğer",
        breed="Gelincik",
        age="1 Yaş",
        gender="Dişi",
        city="Eskişehir",
        temperament="Oyuncu",
        vaccinated="Aşılı",
        neutered="Yok",
        owner="Melda Güz",
        adopter="Lale Kal",
        image="/static/images/pet-26-1.jpg",
        images=["/static/images/pet-26-1.jpg", "/static/images/pet-26-2.jpg"],
        matched=True,
    ),
    Pet(
        id=27,
        name="İpek Böcekleri",
        species="Eklembacaklı",
        breed="İpek Böceği",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="Aydın",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Ada Kaymaz",
        adopter="Poyraz Serttaş",
        image="/static/images/pet-27-1.jpg",
        matched=True,
    ),
    Pet(
        id=28,
        name="Maçiko",
        species="Kuş",
        breed="Muhabbet Kuşu",
        age="1 Yaş",
        gender="Erkek",
        city="Aydın",
        temperament="Neşeli",
        vaccinated="Yok",
        neutered="Yok",
        owner="Ada Kaymaz",
        adopter="Poyraz Serttaş",
        image="/static/images/pet-28-1.jpg",
        matched=True,
    ),
    Pet(
        id=29,
        name="Çöpçü",
        species="Su Canlısı",
        breed="Çöpçü Balığı",
        age="1 Yaş",
        gender="Bilinmiyor",
        city="Sinop",
        temperament="Sakin",
        vaccinated="Yok",
        neutered="Yok",
        owner="Osman Batmaz",
        adopter="Deniz Işıldak",
        image="/static/images/pet-29-1.jpg",
        matched=True,
    ),
    Pet(
        id=30,
        name="Geyda",
        species="Eklembacaklı",
        breed="Geyik Böceği",
        age="1 Yaş",
        gender="Erkek",
        city="Samsun",
        temperament="Güçlü",
        vaccinated="Yok",
        neutered="Yok",
        owner="Şevval Aksoy",
        adopter="Toprak Yaş",
        image="/static/images/pet-30-1.jpg",
        matched=True,
    ),
]
next_id = 31

applications: list[dict[str, object]] = []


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
    result = [p for p in pets if not p.matched]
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


next_app_id = 1


def _owner_email_for_pet(pet: Pet) -> str:
    if pet.owner_email:
        return pet.owner_email
    return next((e for e, u in users.items() if u["full_name"] == pet.owner), "")


# Ekle
@app.post("/api/pets", response_model=Pet, status_code=201)
def add_pet(request: Request, payload: PetCreate) -> Pet:
    global next_id
    user, _, _ = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    pet = Pet(id=next_id, owner=user, owner_email=get_current_email(request) or "", **payload.model_dump())
    next_id += 1
    pets.append(pet)
    return pet


# Eşleştir
@app.post("/api/pets/{pet_id}/match", response_model=Pet)
def toggle_match(request: Request, pet_id: int) -> Pet:
    email = get_current_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    for pet in pets:
        if pet.id == pet_id:
            if _owner_email_for_pet(pet) != email:
                raise HTTPException(status_code=403, detail="Yetkisiz işlem")
            pet.matched = not pet.matched
            return pet
    raise HTTPException(status_code=404, detail="Bulunamadı")


# Sil
@app.delete("/api/pets/{pet_id}", status_code=204)
def remove_pet(request: Request, pet_id: int) -> None:
    email = get_current_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    for idx, pet in enumerate(pets):
        if pet.id == pet_id:
            if _owner_email_for_pet(pet) != email:
                raise HTTPException(status_code=403, detail="Yetkisiz işlem")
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


PRESET_AVATARS = [f"/static/images/avatars/avatar-{i}.jpg" for i in range(1, 7)]

users: dict[str, dict[str, object]] = {
    "lupi@petmatch.com": {"full_name": "Lupi", "password": "123456", "days": 10, "city": "İstanbul", "avatar": PRESET_AVATARS[0]},
    "lucy@petmatch.com": {"full_name": "Lucy Green", "password": "123456", "days": 10, "city": "İstanbul", "avatar": "/static/images/avatars/member-1.jpg"},
    "daniel@petmatch.com": {"full_name": "Daniel Horstel", "password": "123456", "days": 14, "city": "İzmir", "avatar": "/static/images/avatars/member-2.jpg"},
    "hasan@petmatch.com": {"full_name": "Hasan Güzeloğlu", "password": "123456", "days": 28, "city": "Ankara", "avatar": "/static/images/avatars/member-3.jpg"},
    "melda@petmatch.com": {"full_name": "Melda Güz", "password": "123456", "days": 3, "city": "Eskişehir", "avatar": "/static/images/avatars/member-4.jpg"},
    "selim@petmatch.com": {"full_name": "Selim Akkaya", "password": "123456", "days": 18, "city": "Malatya", "avatar": "/static/images/avatars/member-5.jpg"},
    "osman@petmatch.com": {"full_name": "Osman Batmaz", "password": "123456", "days": 7, "city": "Sinop", "avatar": "/static/images/avatars/member-6.jpg"},
    "aleksandr@petmatch.com": {"full_name": "Aleksandr Kuznetsov", "password": "123456", "days": 2, "city": "Rize", "avatar": "/static/images/avatars/member-7.jpg"},
    "sevval@petmatch.com": {"full_name": "Şevval Aksoy", "password": "123456", "days": 3, "city": "Samsun", "avatar": "/static/images/avatars/member-8.jpg"},
    "yigitali@petmatch.com": {"full_name": "Yiğit Ali Güngörmez", "password": "123456", "days": 1, "city": "Ardahan", "avatar": "/static/images/avatars/member-9.jpg"},
    "melike@petmatch.com": {"full_name": "Melike Sönmez", "password": "123456", "days": 35, "city": "Kayseri", "avatar": "/static/images/avatars/member-10.jpg"},
    "ada@petmatch.com": {"full_name": "Ada Kaymaz", "password": "123456", "days": 15, "city": "Aydın", "avatar": "/static/images/avatars/member-11.jpg"},
    "semih@petmatch.com": {"full_name": "Semih Şanlıkılıç", "password": "123456", "days": 5, "city": "İstanbul", "avatar": "/static/images/avatars/member-12.jpg"},
    "selma@petmatch.com": {"full_name": "Selma Hür", "password": "123456", "days": 7, "city": "İzmir", "avatar": "/static/images/avatars/member-13.jpg"},
    "lale@petmatch.com": {"full_name": "Lale Kal", "password": "123456", "days": 2, "city": "Eskişehir", "avatar": "/static/images/avatars/member-14.jpg"},
    "poyraz@petmatch.com": {"full_name": "Poyraz Serttaş", "password": "123456", "days": 7, "city": "Aydın", "avatar": "/static/images/avatars/member-15.jpg"},
    "deniz@petmatch.com": {"full_name": "Deniz Işıldak", "password": "123456", "days": 3, "city": "Sinop", "avatar": "/static/images/avatars/member-16.jpg"},
    "toprak@petmatch.com": {"full_name": "Toprak Yaş", "password": "123456", "days": 2, "city": "Samsun", "avatar": "/static/images/avatars/member-17.jpg"},
}


DEFAULT_TANK_DECORS = [
    "gemi-1.png",
    "kulube-1.png",
    "gemi-2.png",
    "sato-3.png",
    "mercan-3.png",
    "kulube-2.png",
    "sato-1.png",
    "mercan-1.png",
    "gemi-3.png",
    "kulube-3.png",
    "sato-2.png",
    "mercan-2.png",
]


def seed_users() -> None:
    with get_conn() as conn:
        for idx, (email, u) in enumerate(users.items()):
            decor = DEFAULT_TANK_DECORS[idx % len(DEFAULT_TANK_DECORS)]
            light = 1 if idx % 2 == 0 else 0
            conn.execute(
                """
                INSERT OR IGNORE INTO users (email, full_name, password, days, city, avatar, tank_light, tank_decor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (email, u["full_name"], u["password"], u["days"], u["city"], u["avatar"], light, decor),
            )
            conn.execute(
                """
                UPDATE users
                SET tank_light = ?, tank_decor = ?
                WHERE email = ? AND (tank_decor IS NULL OR tank_decor = '')
                """,
                (light, decor, email),
            )
        conn.commit()


seed_users()


SESSION_SECRET = os.getenv("SESSION_SECRET") or secrets.token_hex(32)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"pbkdf2${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    if stored.startswith("pbkdf2$"):
        _, salt, expected_hex = stored.split("$", 2)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    return hmac.compare_digest(password, stored)


def sign_session(email: str) -> str:
    sig = hmac.new(SESSION_SECRET.encode("utf-8"), email.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{email}|{sig}"


def verify_session(token: str | None) -> str | None:
    if not token or "|" not in token:
        return None
    email, sig = token.rsplit("|", 1)
    expected = hmac.new(SESSION_SECRET.encode("utf-8"), email.encode("utf-8"), hashlib.sha256).hexdigest()
    if hmac.compare_digest(sig, expected):
        return email
    return None


def get_current_email(request: Request) -> str | None:
    email = verify_session(request.cookies.get("petmatch_user"))
    if not email:
        return None
    with get_conn() as conn:
        row = conn.execute(
            "SELECT banned, under_review FROM users WHERE email = ?", (email,)
        ).fetchone()
    if row and (int(row["banned"]) or int(row["under_review"])):
        return None
    return email


def set_auth_cookie(resp: RedirectResponse, email: str, request: Request) -> None:
    resp.set_cookie(
        "petmatch_user",
        sign_session(email),
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )


def get_current_user(request: Request) -> tuple[str | None, int, str | None]:
    email = get_current_email(request)
    if not email:
        return None, 0, None
    with get_conn() as conn:
        row = conn.execute("SELECT full_name, days, avatar FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        return str(row["full_name"]), int(row["days"]), str(row["avatar"])
    return None, 0, None


# Ana Sayfa
@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    user, account_days, avatar = get_current_user(request)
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
            "user": user,
            "avatar": avatar,
            "account_days": account_days,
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
    mine: str = "",
) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    email = get_current_email(request)
    items = get_pets(species=species, city=city, gender=gender, q=q)
    with get_conn() as conn:
        banned_rows = conn.execute("SELECT full_name, email FROM users WHERE banned = 1").fetchall()
    banned_names = {str(r["full_name"]) for r in banned_rows} | {str(r["email"]) for r in banned_rows}
    if banned_names:
        items = [p for p in items if p.owner not in banned_names and p.owner_email not in banned_names]
    if user and mine == "hide":
        items = [p for p in items if p.owner != user and p.owner_email != email]
    elif user and mine == "only":
        items = [p for p in items if p.owner == user or p.owner_email == email]
    return templates.TemplateResponse(
        request,
        "animals.html",
        {
            "title": "İlanlar",
            "active": "animals",
            "user": user,
            "avatar": avatar,
            "items": items,
            "categories": CATEGORIES,
            "cities": CITIES,
            "genders": GENDERS,
            "mine": mine,
            "species": species,
            "city": city,
            "gender": gender,
            "q": q,
        },
    )


# İlan Detay
@app.get("/animals/new", response_class=HTMLResponse)
def new_animal_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)  # type: ignore[return-value]
    email = get_current_email(request) or ""
    user_city = "İstanbul"
    with get_conn() as conn:
        row = conn.execute("SELECT city FROM users WHERE email = ?", (email,)).fetchone()
        if row and row["city"]:
            user_city = str(row["city"])
    return templates.TemplateResponse(
        request,
        "animal_new.html",
        {
            "title": "İlan Ver",
            "active": "animals",
            "user": user,
            "avatar": avatar,
            "user_city": user_city,
            "cities": CITIES,
            "species_list": CATEGORIES,
            "genders": GENDERS,
        },
    )


@app.post("/animals/new")
async def create_animal_listing(
    request: Request,
    name: str = Form(...),
    species: str = Form(...),
    breed: str = Form(...),
    age: str = Form(...),
    gender: str = Form(...),
    city: str = Form(...),
    temperament: str = Form(...),
    vaccinated: str = Form("Evet"),
    neutered: str = Form("Hayır"),
    file: UploadFile | None = None,
) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    image_url = "/static/images/avatars/member-1.jpg"
    if file and file.filename:
        uploads_dir = BASE_DIR / "static" / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(file.filename).suffix or ".jpg"
        fname = f"pet_{int(datetime.now().timestamp())}_{random.randint(100,999)}{ext}"
        (uploads_dir / fname).write_bytes(await file.read())
        image_url = f"/static/uploads/{fname}"
    global next_id
    new_id = next_id
    next_id += 1
    pets.insert(
        0,
        Pet(
            id=new_id,
            name=name.strip(),
            species=species,
            breed=breed.strip(),
            age=age.strip(),
            gender=gender,
            city=city,
            temperament=temperament.strip(),
            vaccinated=vaccinated,
            neutered=neutered,
            owner=user,
            owner_email=get_current_email(request) or "",
            image=image_url,
        ),
    )
    return RedirectResponse(url=f"/animals/{new_id}", status_code=303)


@app.get("/animals/{pet_id}/edit", response_class=HTMLResponse)
def edit_animal_page(request: Request, pet_id: int) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)  # type: ignore[return-value]
    pet = next((p for p in pets if p.id == pet_id), None)
    if not pet or _owner_email_for_pet(pet) != (get_current_email(request) or ""):
        raise HTTPException(status_code=403, detail="Bu ilanı düzenleme yetkiniz yok")
    return templates.TemplateResponse(
        request,
        "animal_edit.html",
        {
            "title": f"{pet.name} - Düzenle",
            "active": "animals",
            "user": user,
            "avatar": avatar,
            "pet": pet,
            "cities": CITIES,
            "species_list": CATEGORIES,
            "genders": GENDERS,
        },
    )


@app.post("/animals/{pet_id}/edit")
def update_animal_listing(
    request: Request,
    pet_id: int,
    name: str = Form(...),
    species: str = Form(...),
    breed: str = Form(...),
    age: str = Form(...),
    gender: str = Form(...),
    city: str = Form(...),
    temperament: str = Form(...),
    vaccinated: str = Form("Evet"),
    neutered: str = Form("Hayır"),
) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    pet = next((p for p in pets if p.id == pet_id), None)
    if not pet or _owner_email_for_pet(pet) != (get_current_email(request) or ""):
        raise HTTPException(status_code=403, detail="Bu ilanı düzenleme yetkiniz yok")
    pet.name = name.strip()
    pet.species = species
    pet.breed = breed.strip()
    pet.age = age.strip()
    pet.gender = gender
    pet.city = city
    pet.temperament = temperament.strip()
    pet.vaccinated = vaccinated
    pet.neutered = neutered
    return RedirectResponse(url=f"/animals/{pet_id}", status_code=303)


@app.post("/animals/{pet_id}/delete")
def delete_animal_listing(request: Request, pet_id: int) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    pet = next((p for p in pets if p.id == pet_id), None)
    if not pet or _owner_email_for_pet(pet) != (get_current_email(request) or ""):
        raise HTTPException(status_code=403, detail="Bu ilanı silme yetkiniz yok")
    pets.remove(pet)
    return RedirectResponse(url="/animals", status_code=303)


@app.get("/animals/{pet_id}", response_class=HTMLResponse)
def animal_detail(request: Request, pet_id: int) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    for pet in pets:
        if pet.id == pet_id:
            gallery = pet.images if pet.images else [pet.image]
            return templates.TemplateResponse(
                request,
                "animal_detail.html",
                {
                    "title": pet.name,
                    "active": "animals",
                    "user": user,
                    "avatar": avatar,
                    "pet": pet,
                    "gallery": gallery,
                },
            )
    raise HTTPException(status_code=404, detail="Bulunamadı")


# Başvuru Yap
@app.post("/animals/{pet_id}/apply")
def apply_for_pet(request: Request, pet_id: int, note: str = Form(...)) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    for pet in pets:
        if pet.id == pet_id:
            if pet.owner == user:
                return RedirectResponse(url=f"/animals/{pet_id}", status_code=303)
            global next_app_id
            app_id = next_app_id
            next_app_id += 1
            applications.append(
                {
                    "id": app_id,
                    "pet_id": pet.id,
                    "pet_name": pet.name,
                    "species": pet.species,
                    "breed": pet.breed,
                    "age": pet.age,
                    "gender": pet.gender,
                    "city": pet.city,
                    "applicant": user,
                    "applicant_email": get_current_email(request) or "",
                    "owner": pet.owner,
                    "owner_email": _owner_email_for_pet(pet),
                    "date": "27.12.2026",
                    "note": note.strip(),
                    "status": "Beklemede",
                }
            )
            return RedirectResponse(url="/applications", status_code=303)
    raise HTTPException(status_code=404, detail="Bulunamadı")


# Başvurularım
@app.get("/applications", response_class=HTMLResponse)
def applications_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    email = get_current_email(request) or ""
    pending = [a for a in applications if a.get("applicant_email") == email and a["status"] == "Beklemede"]
    approved = [a for a in applications if a.get("applicant_email") == email and a["status"] == "Onaylandı"]
    rejected = [a for a in applications if a.get("applicant_email") == email and a["status"] == "Reddedildi"]
    adopted = [
        {
            "pet_id": p.id,
            "pet_name": p.name,
            "species": p.species,
            "breed": p.breed,
            "age": p.age,
            "gender": p.gender,
            "city": p.city,
            "date": "Sahiplenildi",
            "note": f"Eski Sahibi: {p.owner}",
            "status": "Sahiplenildi",
            "id": 0,
        }
        for p in pets
        if p.matched and p.adopter == user
    ]
    for p in pets:
        if (
            p.matched
            and (p.owner == user or p.adopter == user)
            and not any(a.get("pet_id") == p.id for a in adopted)
        ):
            adopted.append(
                    {
                        "id": p.id,
                        "pet_id": p.id,
                        "pet_name": p.name,
                        "species": p.species,
                        "breed": p.breed,
                        "age": p.age,
                        "gender": p.gender,
                        "city": p.city,
                        "owner": p.owner,
                        "adopter": p.adopter,
                        "date": "27.12.2026",
                        "note": f"Sahibi: {p.owner} → Sahiplenen: {p.adopter or '-'}",
                    "status": "Sahiplendirildi",
                }
            )
    email = get_current_email(request) or ""
    incoming = [
        a
        for a in applications
        if a.get("owner_email") == email and a.get("status") in ("Beklemede", "Onaylandı")
    ]
    adopted_ids = {a["pet_id"] for a in adopted}
    rehomed = [
        {
            "pet_id": p.id,
            "pet_name": p.name,
            "species": p.species,
            "breed": p.breed,
            "age": p.age,
            "gender": p.gender,
            "city": p.city,
            "date": "Sahiplendirildi",
            "note": f"Yeni Sahibi: {p.adopter}",
            "status": "Sahiplendirildi",
            "id": 0,
        }
        for p in pets
        if p.matched and p.id not in adopted_ids and (p.owner == user or (email and p.owner_email == email))
    ]
    return templates.TemplateResponse(
        request,
        "applications.html",
        {
            "title": "Başvurularım",
            "active": "applications",
            "user": user,
            "avatar": avatar,
            "pending": pending,
            "approved": approved,
            "rejected": rejected,
            "adopted": adopted,
            "rehomed": rehomed,
            "incoming": incoming,
        },
    )


def _get_app_or_404(app_id: int) -> dict[str, object]:
    item = next((a for a in applications if a["id"] == app_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Başvuru bulunamadı")
    return item


# Başvuru Onay / Red / Sahiplendirildi / Sil
@app.post("/applications/{app_id}/approve")
def approve_application(request: Request, app_id: int) -> RedirectResponse:
    email = get_current_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    item = _get_app_or_404(app_id)
    if item.get("owner_email") != email:
        raise HTTPException(status_code=403, detail="Yetkisiz işlem")
    item["status"] = "Onaylandı"
    return RedirectResponse(url="/applications", status_code=303)


@app.post("/applications/{app_id}/reject")
def reject_application(request: Request, app_id: int) -> RedirectResponse:
    email = get_current_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    item = _get_app_or_404(app_id)
    if item.get("owner_email") != email:
        raise HTTPException(status_code=403, detail="Yetkisiz işlem")
    item["status"] = "Reddedildi"
    return RedirectResponse(url="/applications", status_code=303)


@app.post("/applications/{app_id}/adopt")
def adopt_application(request: Request, app_id: int) -> RedirectResponse:
    email = get_current_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    item = _get_app_or_404(app_id)
    if item.get("owner_email") != email:
        raise HTTPException(status_code=403, detail="Yetkisiz işlem")
    item["status"] = "Sahiplendirildi"
    for pet in pets:
        if pet.id == item.get("pet_id"):
            pet.matched = True
            pet.adopter = str(item.get("applicant") or "")
            break
    return RedirectResponse(url="/applications", status_code=303)


# Sohbet
@app.get("/chat", response_class=HTMLResponse)
def chat_list_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)  # type: ignore[return-value]
    email = get_current_email(request) or ""
    chats = [
        a
        for a in applications
        if a["status"] in ("Onaylandı", "Sahiplendirildi")
        and (a.get("applicant_email") == email or a.get("owner_email") == email)
    ]
    return templates.TemplateResponse(
        request,
        "chat_list.html",
        {"title": "Sohbet", "active": "chat", "user": user, "avatar": avatar, "chats": chats},
    )


@app.get("/applications/{app_id}/chat", response_class=HTMLResponse)
def chat_page(request: Request, app_id: int) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)  # type: ignore[return-value]
    app_item = next((a for a in applications if a["id"] == app_id), None)
    if not app_item or app_item["status"] not in ("Onaylandı", "Sahiplendirildi"):
        raise HTTPException(status_code=403, detail="Sohbet yetkisi yok")
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT sender, text, created_at FROM messages WHERE app_id = ? ORDER BY id",
            (app_id,),
        ).fetchall()
        row_closed = conn.execute(
            "SELECT chat_closed FROM applications WHERE id = ?", (app_id,)
        ).fetchone()
    chat_closed = bool(app_item.get("chat_closed")) or (bool(row_closed["chat_closed"]) if row_closed else False)
    return templates.TemplateResponse(
        request,
        "chat.html",
        {
            "title": "Sohbet",
            "active": "chat",
            "user": user,
            "avatar": avatar,
            "app": app_item,
            "chat_closed": chat_closed,
            "messages": [dict(r) for r in rows],
        },
    )


@app.post("/applications/{app_id}/chat")
def send_chat(request: Request, app_id: int, text: str = Form(...)) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    app_item = next((a for a in applications if a["id"] == app_id), None)
    if app_item and app_item.get("chat_closed"):
        return RedirectResponse(url=f"/applications/{app_id}/chat", status_code=303)
    with get_conn() as conn:
        row_closed = conn.execute(
            "SELECT chat_closed FROM applications WHERE id = ?", (app_id,)
        ).fetchone()
        if row_closed and row_closed["chat_closed"]:
            return RedirectResponse(url=f"/applications/{app_id}/chat", status_code=303)
        conn.execute(
            "INSERT INTO messages (app_id, sender, text, created_at) VALUES (?, ?, ?, ?)",
            (app_id, user, text.strip(), datetime.now().strftime("%H:%M")),
        )
        conn.commit()
    return RedirectResponse(url=f"/applications/{app_id}/chat", status_code=303)


@app.post("/applications/{app_id}/close-chat")
def close_chat(request: Request, app_id: int) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    applications[:] = [a for a in applications if a["id"] != app_id]
    with get_conn() as conn:
        conn.execute("DELETE FROM messages WHERE app_id = ?", (app_id,))
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        conn.commit()
    return RedirectResponse(url="/applications", status_code=303)


# Başvuru İptal
@app.post("/applications/{app_id}/cancel")
def cancel_application(request: Request, app_id: int) -> RedirectResponse:
    email = get_current_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Giriş yapmalısınız")
    item = _get_app_or_404(app_id)
    if item.get("applicant_email") != email:
        raise HTTPException(status_code=403, detail="Yetkisiz işlem")
    applications.remove(item)
    return RedirectResponse(url="/applications", status_code=303)


# Hakkımızda
@app.get("/about", response_class=HTMLResponse)
def about_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    return templates.TemplateResponse(
        request,
        "about.html",
        {
            "title": "Hakkımızda",
            "active": "about",
            "user": user,
            "avatar": avatar,
        },
    )


balance = 0

SHOP_ITEMS = [
    {"id": 1, "name": "Deniz Yosunu", "icon": "🌿", "desc": "Akvaryum tabanı için yeşil yosun", "price": 50},
    {"id": 2, "name": "Mercan Kayası", "icon": "🪨", "desc": "Doğal görünümlü süs kayası", "price": 100},
    {"id": 3, "name": "Altın Balık Rengi", "icon": "🐠", "desc": "Balıkların rengini değiştirir", "price": 150},
    {"id": 4, "name": "Özel Yem", "icon": "✨", "desc": "Parlayan yem tanecikleri", "price": 80},
]


# Akvaryum
@app.get("/aquarium", response_class=HTMLResponse)
def aquarium_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    email = get_current_email(request)
    fish_count = (
        sum(1 for p in pets if p.matched and (p.owner == user or p.adopter == user))
        if user
        else 0
    )
    tank_light = 0
    tank_decor = ""
    if email:
        with get_conn() as conn:
            row = conn.execute(
                "SELECT tank_light, tank_decor FROM users WHERE email = ?", (email,)
            ).fetchone()
            if row:
                tank_light = int(row["tank_light"])
                tank_decor = str(row["tank_decor"])
    return templates.TemplateResponse(
        request,
        "aquarium.html",
        {
            "title": "Akvaryum",
            "active": "aquarium",
            "user": user,
            "avatar": avatar,
            "fish_count": fish_count,
            "balance": balance,
            "tank_light": tank_light,
            "tank_decor": tank_decor,
        },
    )


@app.post("/aquarium/save")
def save_aquarium(
    request: Request, light: int = Form(0), decor: str = Form("")
) -> dict[str, str]:
    email = get_current_email(request)
    if email:
        with get_conn() as conn:
            conn.execute(
                "UPDATE users SET tank_light = ?, tank_decor = ? WHERE email = ?",
                (light, decor, email),
            )
            conn.commit()
    return {"status": "ok"}


# Giriş
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    return templates.TemplateResponse(
        request, "login.html", {"title": "Giriş Yap", "active": "", "user": user, "avatar": avatar}
    )


@app.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request, email: str = Form(...), password: str = Form(...)
) -> HTMLResponse:
    key = email.strip().lower()
    if len(password) < 6:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "title": "Kayıt Ol",
                "active": "",
                "user": None,
                "presets": PRESET_AVATARS,
                "cities": CITIES,
                "error": "Şifre en az 6 karakter olmalıdır.",
            },
            status_code=400,
        )
    with get_conn() as conn:
        row = conn.execute(
            "SELECT password, banned, under_review FROM users WHERE email = ?", (key,)
        ).fetchone()
    if not row or not verify_password(password, str(row["password"])):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"title": "Giriş Yap", "active": "", "user": None, "error": "E-posta veya şifre hatalı."},
            status_code=400,
        )
    if int(row["banned"]):
        return templates.TemplateResponse(
            request,
            "blocked.html",
            {
                "title": "Hesap Banlandı",
                "active": "",
                "user": None,
                "heading": "Hesabınız Banlandı",
                "message": "Hesabınız yönetici tarafından banlanmıştır. Bu süre boyunca giriş yapamazsınız.",
            },
            status_code=403,
        )
    if int(row["under_review"]):
        return templates.TemplateResponse(
            request,
            "blocked.html",
            {
                "title": "Hesap İncelemede",
                "active": "",
                "user": None,
                "heading": "Hesabınız İncelemeye Alındı",
                "message": "Hesabınız 3 uyarı aldığı için incelemeye alınmıştır. Yönetici incelemesi tamamlanana kadar giriş yapamazsınız.",
            },
            status_code=403,
        )
    resp = RedirectResponse(url="/", status_code=303)
    set_auth_cookie(resp, key, request)
    return resp


# Kayıt
@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    return templates.TemplateResponse(
        request,
        "register.html",
        {
            "title": "Kayıt Ol",
            "active": "",
            "user": user,
            "avatar": avatar,
            "presets": PRESET_AVATARS,
            "cities": CITIES,
        },
    )


reset_codes: dict[str, str] = {}


@app.get("/forgot-password", response_class=HTMLResponse)
def forgot_password_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "forgot_password.html",
        {"title": "Şifremi Unuttum", "active": "", "user": None, "step": "email"},
    )


@app.post("/forgot-password", response_class=HTMLResponse)
def forgot_password_submit(request: Request, email: str = Form(...)) -> HTMLResponse:
    key = email.strip().lower()
    now = datetime.now()
    existing = reset_codes.get(key)
    if existing and isinstance(existing, dict) and (now - existing["created_at"]).total_seconds() < 60:
        return templates.TemplateResponse(
            request,
            "forgot_password.html",
            {
                "title": "Şifremi Unuttum",
                "active": "",
                "user": None,
                "step": "email",
                "error": "Lütfen yeni kod istemeden önce 1 dakika bekleyin.",
            },
            status_code=429,
        )
    with get_conn() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE email = ?", (key,)).fetchone()
    if exists:
        code = f"{100000 + secrets.randbelow(900000)}"
        reset_codes[key] = {
            "code": code,
            "created_at": now,
            "expires": now + timedelta(seconds=160),
            "attempts": 0,
        }
        smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
        smtp_user = os.getenv("SMTP_USER") or os.getenv("SMTP_EMAIL", "")
        smtp_from = os.getenv("SMTP_FROM") or os.getenv("SMTP_EMAIL", "")
        smtp_password = os.getenv("SMTP_PASSWORD", "")
        resend_key = os.getenv("RESEND_API_KEY", "")
        brevo_key = os.getenv("BREVO_API_KEY", "")
        sent = False
        if brevo_key:
            try:
                payload = json.dumps(
                    {
                        "sender": {"name": "PetMatch", "email": smtp_from or "yazilimpyoje@gmail.com"},
                        "to": [{"email": key}],
                        "subject": "PetMatch Şifre Sıfırlama Kodu",
                        "textContent": f"PetMatch şifre sıfırlama kodunuz: {code}",
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    "https://api.brevo.com/v3/smtp/email",
                    data=payload,
                    headers={
                        "api-key": brevo_key,
                        "Content-Type": "application/json",
                        "accept": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    resp.read()
                sent = True
            except (urllib.error.URLError, OSError) as exc:
                print(f"Brevo API error: {exc}")
        if not sent and resend_key:
            try:
                payload = json.dumps(
                    {
                        "from": "PetMatch <onboarding@resend.dev>",
                        "to": [key],
                        "subject": "PetMatch Şifre Sıfırlama Kodu",
                        "text": f"PetMatch şifre sıfırlama kodunuz: {code}",
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    "https://api.resend.com/emails",
                    data=payload,
                    headers={
                        "Authorization": f"Bearer {resend_key}",
                        "Content-Type": "application/json",
                        "User-Agent": "PetMatch/1.0",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    resp.read()
                sent = True
            except (urllib.error.URLError, OSError) as exc:
                print(f"Resend error: {exc}")
        if not sent and smtp_user and smtp_password:
            try:
                msg = EmailMessage()
                msg["Subject"] = "PetMatch Şifre Sıfırlama Kodu"
                msg["From"] = smtp_from or smtp_user
                msg["To"] = key
                msg.set_content(f"PetMatch şifre sıfırlama kodunuz: {code}")
                with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as srv:
                    srv.starttls()
                    srv.login(smtp_user, smtp_password)
                    srv.send_message(msg)
                sent = True
            except (smtplib.SMTPException, OSError) as exc:
                print(f"SMTP error: {exc}")
        if not sent:
            return templates.TemplateResponse(
                request,
                "forgot_password.html",
                {
                    "title": "Şifremi Unuttum",
                    "active": "",
                    "user": None,
                    "step": "email",
                    "error": "E-posta gönderilemedi, lütfen daha sonra tekrar deneyin.",
                },
                status_code=503,
            )
    return templates.TemplateResponse(
        request,
        "forgot_password.html",
        {
            "title": "Şifremi Unuttum",
            "active": "",
            "user": None,
            "step": "verify",
            "email": key,
            "countdown": 160,
            "info": "Eğer bu e-posta sistemimizde kayıtlıysa doğrulama kodu gönderildi.",
        },
    )


@app.post("/reset-password", response_class=HTMLResponse)
def reset_password_submit(
    request: Request,
    email: str = Form(...),
    code: str = Form(...),
    new_password: str = Form(...),
) -> HTMLResponse:
    key = email.strip().lower()
    clean_code = "".join(ch for ch in code if ch.isdigit())
    entry = reset_codes.get(key)
    if not entry or datetime.now() > entry["expires"]:
        reset_codes.pop(key, None)
        return templates.TemplateResponse(
            request,
            "forgot_password.html",
            {
                "title": "Şifremi Unuttum",
                "active": "",
                "user": None,
                "step": "email",
                "error": "Doğrulama kodunun süresi dolmuş. Lütfen yeni kod isteyin.",
            },
            status_code=400,
        )
    if entry["attempts"] >= 5:
        reset_codes.pop(key, None)
        return templates.TemplateResponse(
            request,
            "forgot_password.html",
            {
                "title": "Şifremi Unuttum",
                "active": "",
                "user": None,
                "step": "email",
                "error": "Çok fazla hatalı deneme. Lütfen yeni kod isteyin.",
            },
            status_code=429,
        )
    if entry["code"] != clean_code:
        entry["attempts"] += 1
        return templates.TemplateResponse(
            request,
            "forgot_password.html",
            {
                "title": "Şifremi Unuttum",
                "active": "",
                "user": None,
                "step": "verify",
                "email": key,
                "error": "Doğrulama kodu hatalı.",
            },
            status_code=400,
        )
    if len(new_password) < 6:
        return templates.TemplateResponse(
            request,
            "forgot_password.html",
            {
                "title": "Şifremi Unuttum",
                "active": "",
                "user": None,
                "step": "verify",
                "email": key,
                "error": "Yeni şifre en az 6 karakter olmalıdır.",
            },
            status_code=400,
        )
    with get_conn() as conn:
        conn.execute("UPDATE users SET password = ? WHERE email = ?", (hash_password(new_password), key))
        conn.commit()
    reset_codes.pop(key, None)
    return RedirectResponse(url="/login", status_code=303)  # type: ignore[return-value]


@app.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    city: str = Form(...),
    password: str = Form(...),
    avatar_choice: str = Form(""),
) -> HTMLResponse:
    key = email.strip().lower()
    if len(password) < 6:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "title": "Kayıt Ol",
                "active": "",
                "user": None,
                "presets": PRESET_AVATARS,
                "cities": CITIES,
                "error": "Şifre en az 6 karakter olmalıdır.",
            },
            status_code=400,
        )
    with get_conn() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE email = ?", (key,)).fetchone()
    if exists:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "title": "Kayıt Ol",
                "active": "",
                "user": None,
                "presets": PRESET_AVATARS,
                "cities": CITIES,
                "error": "Bu e-posta zaten kayıtlı.",
            },
            status_code=400,
        )
    chosen = avatar_choice if avatar_choice in PRESET_AVATARS else random.choice(PRESET_AVATARS)
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (email, full_name, password, days, city, avatar)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (key, full_name.strip(), hash_password(password), 1, city, chosen),
        )
        conn.commit()
    resp = RedirectResponse(url="/", status_code=303)
    set_auth_cookie(resp, key, request)
    return resp


# Profil
@app.get("/profile", response_class=HTMLResponse)
def profile_page(request: Request) -> HTMLResponse:
    user, days, avatar = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "title": "Profilim",
            "active": "",
            "user": user,
            "avatar": avatar,
            "days": days,
            "presets": PRESET_AVATARS,
        },
    )


@app.post("/profile/preset")
def select_preset_avatar(request: Request, avatar_choice: str = Form(...)) -> RedirectResponse:
    email = get_current_email(request)
    if not email:
        return RedirectResponse(url="/login", status_code=303)
    if avatar_choice in PRESET_AVATARS:
        with get_conn() as conn:
            conn.execute("UPDATE users SET avatar = ? WHERE email = ?", (avatar_choice, email))
            conn.commit()
    return RedirectResponse(url="/profile", status_code=303)


@app.post("/profile/avatar")
async def upload_avatar(request: Request, file: UploadFile) -> RedirectResponse:
    email = get_current_email(request)
    if not email:
        return RedirectResponse(url="/login", status_code=303)
    uploads_dir = BASE_DIR / "static" / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(file.filename or "avatar.png").suffix or ".png"
    safe_name = f"{email.replace('@', '_').replace('.', '_')}{ext}"
    dest = uploads_dir / safe_name
    dest.write_bytes(await file.read())
    avatar_url = f"/static/uploads/{safe_name}"
    with get_conn() as conn:
        conn.execute("UPDATE users SET avatar = ? WHERE email = ?", (avatar_url, email))
        conn.commit()
    return RedirectResponse(url="/profile", status_code=303)


# Üye Profili
@app.get("/user/{owner_name}", response_class=HTMLResponse)
def public_user_profile(request: Request, owner_name: str) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    for u in users.values():
        if str(u["full_name"]).lower() == owner_name.lower():
            owner_fish = sum(
                1
                for p in pets
                if p.matched and (p.owner == u["full_name"] or p.adopter == u["full_name"])
            )
            tank_light = 0
            tank_decor = ""
            with get_conn() as conn:
                row = conn.execute(
                    "SELECT tank_light, tank_decor FROM users WHERE full_name = ?",
                    (str(u["full_name"]),),
                ).fetchone()
                if row:
                    tank_light = int(row["tank_light"])
                    tank_decor = str(row["tank_decor"])
            return templates.TemplateResponse(
                request,
                "user_profile.html",
                {
                    "title": str(u["full_name"]),
                    "active": "",
                    "user": user,
                    "avatar": avatar,
                    "owner": u,
                    "fish_count": owner_fish,
                    "tank_light": tank_light,
                    "tank_decor": tank_decor,
                },
            )
    raise HTTPException(status_code=404, detail="Üye bulunamadı")


# Raporlar (Sadece Admin: Lupi)
def _require_admin(request: Request) -> str:
    email = get_current_email(request)
    if email != "lupi@petmatch.com":
        raise HTTPException(status_code=403, detail="Yetkisiz erişim")
    return email


@app.get("/reports", response_class=HTMLResponse)
def reports_page(request: Request) -> HTMLResponse:
    user, _, avatar = get_current_user(request)
    _require_admin(request)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT r.id, r.reporter, r.reported, r.reason, r.image, r.created_at, r.status,
                   COALESCE(u.email, '') AS reported_email,
                   COALESCE(u.warnings, 0) AS warnings, COALESCE(u.banned, 0) AS banned,
                   COALESCE(u.under_review, 0) AS under_review
            FROM reports r
            LEFT JOIN users u ON u.full_name = r.reported OR u.email = r.reported
            ORDER BY r.id DESC
            """
        ).fetchall()
    return templates.TemplateResponse(
        request,
        "reports.html",
        {
            "title": "Raporlar",
            "active": "reports",
            "user": user,
            "avatar": avatar,
            "reports": [dict(r) for r in rows],
        },
    )


@app.post("/reports/{report_id}/warn")
def warn_reported_user(
    request: Request, report_id: int, warn_reason: str = Form("")
) -> RedirectResponse:
    _require_admin(request)
    with get_conn() as conn:
        rep = conn.execute("SELECT reported, reason FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Rapor bulunamadı")
        reported = str(rep["reported"])
        reason_text = warn_reason.strip() or str(rep["reason"])
        conn.execute(
            "UPDATE users SET warnings = warnings + 1 WHERE full_name = ? OR email = ?",
            (reported, reported),
        )
        u = conn.execute(
            "SELECT email, warnings FROM users WHERE full_name = ? OR email = ?",
            (reported, reported),
        ).fetchone()
        new_warnings = int(u["warnings"]) if u else 1
        if u:
            conn.execute(
                "INSERT INTO notifications (user_email, message, created_at) VALUES (?, ?, ?)",
                (
                    str(u["email"]),
                    f"Yöneticiden uyarı aldınız ({new_warnings}/3). Sebep: {reason_text}",
                    datetime.now().strftime("%d.%m.%Y %H:%M"),
                ),
            )
        if new_warnings >= 3:
            conn.execute(
                "UPDATE users SET under_review = 1 WHERE full_name = ? OR email = ?",
                (reported, reported),
            )
            new_status = "İncelemeye Alındı (3 Uyarı)"
        else:
            new_status = "Uyarı Verildi"
        conn.execute("UPDATE reports SET status = ? WHERE id = ?", (new_status, report_id))
        conn.commit()
    return RedirectResponse(url="/reports", status_code=303)


@app.post("/reports/{report_id}/review-complete")
def complete_user_review(request: Request, report_id: int) -> RedirectResponse:
    _require_admin(request)
    with get_conn() as conn:
        rep = conn.execute("SELECT reported FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Rapor bulunamadı")
        reported = str(rep["reported"])
        conn.execute(
            "UPDATE users SET under_review = 0, warnings = 0 WHERE full_name = ? OR email = ?",
            (reported, reported),
        )
        conn.execute(
            "UPDATE reports SET status = 'İnceleme Tamamlandı' WHERE id = ?",
            (report_id,),
        )
        conn.commit()
    return RedirectResponse(url="/reports", status_code=303)


@app.get("/api/notifications")
def get_notifications(request: Request) -> dict[str, object]:
    email = get_current_email(request)
    if not email:
        return {"items": [], "unread": 0}
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, message, is_read, created_at FROM notifications WHERE user_email = ? ORDER BY id DESC LIMIT 10",
            (email,),
        ).fetchall()
    items = [dict(r) for r in rows]
    unread = sum(1 for i in items if not i["is_read"])
    return {"items": items, "unread": unread}


@app.post("/api/notifications/read")
def mark_notifications_read(request: Request) -> dict[str, bool]:
    email = get_current_email(request)
    if email:
        with get_conn() as conn:
            conn.execute("UPDATE notifications SET is_read = 1 WHERE user_email = ?", (email,))
            conn.commit()
    return {"ok": True}


@app.post("/reports/{report_id}/escalate")
def escalate_report(request: Request, report_id: int) -> RedirectResponse:
    _require_admin(request)
    with get_conn() as conn:
        rep = conn.execute("SELECT id FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Rapor bulunamadı")
        conn.execute(
            "UPDATE reports SET status = 'Destek Ekibine İletildi' WHERE id = ?",
            (report_id,),
        )
        conn.commit()
    return RedirectResponse(url="/reports?msg=Destek+ekibine+mesaj+gitmi%C5%9Ftir", status_code=303)


@app.post("/reports/{report_id}/ban")
def ban_from_report(request: Request, report_id: int) -> RedirectResponse:
    _require_admin(request)
    with get_conn() as conn:
        rep = conn.execute("SELECT reported FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Rapor bulunamadı")
        reported = str(rep["reported"])
        conn.execute(
            "UPDATE users SET banned = 1 WHERE (full_name = ? OR email = ?) AND email != 'lupi@petmatch.com'",
            (reported, reported),
        )
        conn.execute("UPDATE reports SET status = 'Banlandı' WHERE id = ?", (report_id,))
        conn.commit()
    return RedirectResponse(url="/reports", status_code=303)


@app.post("/admin/ban")
def admin_ban_user(request: Request, target: str = Form(...)) -> RedirectResponse:
    _require_admin(request)
    t = target.strip()
    if t:
        with get_conn() as conn:
            conn.execute(
                "UPDATE users SET banned = 1 WHERE (full_name = ? OR email = ?) AND email != 'lupi@petmatch.com'",
                (t, t.lower()),
            )
            conn.commit()
    return RedirectResponse(url="/reports", status_code=303)


@app.post("/reports/{report_id}/unban")
def unban_from_report(request: Request, report_id: int) -> RedirectResponse:
    _require_admin(request)
    with get_conn() as conn:
        rep = conn.execute("SELECT reported FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not rep:
            raise HTTPException(status_code=404, detail="Rapor bulunamadı")
        reported = str(rep["reported"])
        conn.execute(
            "UPDATE users SET banned = 0, under_review = 0, warnings = 0 WHERE full_name = ? OR email = ?",
            (reported, reported),
        )
        conn.execute("UPDATE reports SET status = 'Ban Kaldırıldı' WHERE id = ?", (report_id,))
        conn.commit()
    return RedirectResponse(url="/reports?msg=Kullan%C4%B1c%C4%B1+ban%C4%B1+kald%C4%B1r%C4%B1ld%C4%B1", status_code=303)


@app.post("/admin/unban")
def admin_unban_user(request: Request, target: str = Form(...)) -> RedirectResponse:
    _require_admin(request)
    t = target.strip()
    if t:
        with get_conn() as conn:
            conn.execute(
                "UPDATE users SET banned = 0, under_review = 0, warnings = 0 WHERE full_name = ? OR email = ?",
                (t, t.lower()),
            )
            conn.commit()
    return RedirectResponse(url="/reports?msg=Kullan%C4%B1c%C4%B1+ban%C4%B1+kald%C4%B1r%C4%B1ld%C4%B1", status_code=303)


@app.post("/reports")
async def create_report(
    request: Request,
    reported: str = Form(...),
    reason: str = Form(...),
    file: UploadFile | None = None,
) -> RedirectResponse:
    user, _, _ = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    img_url = ""
    if file and file.filename:
        uploads_dir = BASE_DIR / "static" / "uploads"
        uploads_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(file.filename).suffix or ".png"
        fname = f"report_{datetime.now().strftime('%Y%m%d%H%M%S')}{ext}"
        (uploads_dir / fname).write_bytes(await file.read())
        img_url = f"/static/uploads/{fname}"
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO reports (reporter, reported, reason, image, created_at) VALUES (?, ?, ?, ?, ?)",
            (user, reported, reason.strip(), img_url, datetime.now().strftime("%d.%m.%Y %H:%M")),
        )
        conn.commit()
    return RedirectResponse(url="/chat", status_code=303)


# Çıkış
@app.get("/logout")
def logout() -> RedirectResponse:
    resp = RedirectResponse(url="/", status_code=303)
    resp.delete_cookie("petmatch_user")
    return resp
