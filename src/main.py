from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from contextlib import asynccontextmanager
from datetime import UTC
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from PIL import Image, UnidentifiedImageError
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.db import (
    DB_PATH,
    bootstrap_lupi_admin,
    get_conn,
    hash_password,
    init_db,
    token_hash,
    verify_password,
)
from src.mail import mail_enabled, send_account_mail
from src.seed import (
    CATEGORIES,
    CITIES,
    GENDERS,
    PLANTS,
    PRESET_AVATARS,
    SHOP_ITEMS,
    PetCreate,
)

BASE_DIR = Path(__file__).resolve().parent
SESSION_SECONDS = 60 * 60 * 24 * 7
MAX_IMAGE_BYTES = 5 * 1024 * 1024
DECOR_FILES = {f"{kind}-{n}.png" for kind in ("gemi", "kulube", "mercan", "sato")
               for n in range(1, 4)}


def csrf_value(token: str) -> str:
    return hashlib.sha256(("csrf:" + token).encode()).hexdigest()


async def check_csrf(request: Request) -> None:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if origin or referer:
        supplied = urlsplit(origin or referer or "")
        expected = urlsplit(os.getenv("PUBLIC_ORIGIN") or str(request.base_url))
        if (supplied.scheme, supplied.netloc.lower()) != (expected.scheme, expected.netloc.lower()):
            raise HTTPException(403, "İstek kaynağı geçersiz.")
    if request.state.session_token:
        provided = request.headers.get("x-csrf-token", "")
        if not provided and request.headers.get("content-type", "").split(";")[0] in {
            "application/x-www-form-urlencoded", "multipart/form-data"
        }:
            provided = str((await request.form()).get("csrf_token", ""))
        if not provided.isascii() or not secrets.compare_digest(provided, csrf_value(request.state.session_token)):
            raise HTTPException(403, "İstek doğrulaması başarısız.")


init_db()
bootstrap_lupi_admin()
if os.getenv("REQUIRE_EMAIL_VERIFICATION", "").lower() == "true" and not mail_enabled():
    raise RuntimeError("E-posta doğrulaması için SMTP ve PUBLIC_ORIGIN ayarları gerekli.")
@asynccontextmanager
async def lifespan(app):
    destination = os.getenv("BACKUP_DIR", "")
    stop = threading.Event()
    worker = None
    if destination:
        from src.backup import create_backup

        def run_backups():
            while not stop.is_set():
                try:
                    create_backup(Path(destination))
                except (OSError, ValueError, sqlite3.Error):
                    logging.getLogger(__name__).exception("Yedekleme başarısız.")
                stop.wait(86400)

        worker = threading.Thread(target=run_backups, daemon=True)
        worker.start()
    try:
        yield
    finally:
        stop.set()
        if worker:
            worker.join(timeout=5)


app = FastAPI(title="PetMatch", version="2.1.0", dependencies=[Depends(check_csrf)], lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

NOTICES = {
    "login": "Bu işlem için giriş yapın.",
    "points": "Bu ürünü almak için yeterli puanınız yok.",
    "conflict": "İşlem yapılamadı. Kaydın güncel durumunu kontrol edin.",
    "invalid": "Girilen bilgileri kontrol edin.",
    "verify": "Hesabınızı doğrulamak için e-posta bağlantısını kontrol edin.",
    "mail": "Adres kayıtlıysa ve e-posta hizmeti açıksa bağlantı gönderilir.",
    "password": "Şifreniz güncellendi. Tekrar giriş yapın.",
    "verified": "E-posta adresiniz doğrulandı. Giriş yapabilirsiniz.",
}


@app.exception_handler(StarletteHTTPException)
async def html_form_errors(request: Request, exc: StarletteHTTPException):
    if request.method == "POST" and "text/html" in request.headers.get("accept", ""):
        path = request.url.path
        if exc.status_code == 401:
            return redirect("/login?notice=login")
        if path.startswith("/shop/") and exc.status_code == 409:
            return redirect("/shop?notice=points")
        if path.startswith(("/animals/", "/applications/", "/donate/", "/profile/", "/shop/", "/listings/")):
            if exc.status_code in (409, 422):
                return redirect("/applications?notice=conflict" if path.startswith("/applications/")
                                else "/animals?notice=invalid" if path.startswith("/animals/")
                                else "/profile?notice=invalid" if path.startswith("/profile/")
                                else "/donate?notice=invalid")
    return await http_exception_handler(request, exc)


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        chunks = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > MAX_IMAGE_BYTES + 1024 * 1024:
                from starlette.responses import JSONResponse
                return await JSONResponse({"detail": "İstek çok büyük."}, status_code=413)(scope, receive, send)
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body = b"".join(chunks)
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


@app.middleware("http")
async def load_session(request: Request, call_next):
    token = request.cookies.get("petmatch_session", "")
    request.state.account = None
    request.state.session_token = ""
    if token and len(token) <= 128:
        with get_conn() as conn:
            row = conn.execute(
                """SELECT u.* FROM sessions s JOIN users u ON u.email=s.email
                   WHERE s.token_hash=? AND s.expires_at>?""",
                (token_hash(token), int(time.time())),
            ).fetchone()
        if row:
            request.state.account = dict(row)
            request.state.session_token = token
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_IMAGE_BYTES + 1024 * 1024:
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "İstek çok büyük."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def account(request: Request) -> dict:
    if not request.state.account:
        raise HTTPException(401, "Giriş yapmalısınız.")
    return request.state.account


def admin(request: Request) -> bool:
    current = request.state.account
    configured = os.getenv("ADMIN_EMAIL", "").strip().lower()
    return bool(current and configured and current["email"] == configured)


def days_for(row: dict) -> int:
    return max(1, (int(time.time()) - row["created_at"]) // 86400 + 1)


def render(request: Request, name: str, **context):
    current = request.state.account
    values = {
        "user": current["full_name"] if current else None,
        "avatar": current["avatar"] if current else None,
        "account_days": days_for(current) if current else 0,
        "is_admin": admin(request),
        "csrf_token": csrf_value(request.state.session_token) if current else "",
        "notice": NOTICES.get(request.query_params.get("notice", "")),
    }
    values.update(context)
    return templates.TemplateResponse(request, name, values)


def redirect(path: str):
    return RedirectResponse(path, status_code=303)


def start_session(request: Request, email: str):
    token = secrets.token_urlsafe(32)
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at<=?", (int(time.time()),))
        if request.state.session_token:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(request.state.session_token),))
        conn.execute("INSERT INTO sessions VALUES(?,?,?)",
                     (token_hash(token), email, int(time.time()) + SESSION_SECONDS))
    response = redirect("/")
    secure = os.getenv("COOKIE_SECURE", "").lower() == "true" or request.url.scheme == "https"
    response.set_cookie("petmatch_session", token, max_age=SESSION_SECONDS, httponly=True,
                        secure=secure, samesite="lax", path="/")
    response.delete_cookie("petmatch_user")
    return response


def pet_rows(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT p.*, u.full_name AS owner, a.full_name AS adopter
           FROM pets p JOIN users u ON u.email=p.owner_email
           LEFT JOIN users a ON a.email=p.adopter_email ORDER BY p.id"""
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["images"] = json.loads(item["images"])
        item["matched"] = bool(item["matched"])
        result.append(item)
    return result


def find_pet(conn, pet_id: int) -> dict:
    for pet in pet_rows(conn):
        if pet["id"] == pet_id:
            return pet
    raise HTTPException(404, "İlan bulunamadı.")


def search_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.casefold().replace("ı", "i"))
    return "".join(c for c in normalized if not unicodedata.combining(c))


def filtered_pets(species="", city="", gender="", q="") -> list[dict]:
    with get_conn() as conn:
        result = [p for p in pet_rows(conn) if not p["matched"]]
    for key, value in (("species", species), ("city", city), ("gender", gender)):
        if value and value != "Tümü":
            result = [p for p in result if search_key(p[key]) == search_key(value)]
    if q.strip():
        term = search_key(q.strip())
        result = [p for p in result if any(term in search_key(p[k])
                  for k in ("name", "breed", "city", "temperament"))]
    return result


@app.get("/health")
def health():
    try:
        with get_conn() as conn:
            ready = conn.execute("SELECT value FROM settings WHERE key='seeded'").fetchone()
            conn.execute("SELECT id FROM pets LIMIT 1").fetchone()
            conn.execute("SELECT id FROM applications LIMIT 1").fetchone()
        if not ready:
            raise HTTPException(503, "Veritabanı hazır değil.")
    except sqlite3.Error as exc:
        raise HTTPException(503, "Veritabanına erişilemiyor.") from exc
    return {"status": "ok"}


@app.get("/")
def index(request: Request):
    import random
    with get_conn() as conn:
        all_pets = pet_rows(conn)
    return render(request, "home.html", title="Ana Sayfa", active="home",
                  plant=random.choice(PLANTS), featured=[p for p in all_pets if not p["matched"]][:4],
                  stats={"total": len(all_pets), "matched": sum(p["matched"] for p in all_pets)})


@app.get("/animals")
def animals(request: Request, species: str = "Tümü", city: str = "Tümü",
            gender: str = "Tümü", q: str = ""):
    return render(request, "animals.html", title="İlanlar", active="animals",
                  items=filtered_pets(species, city, gender, q), categories=CATEGORIES,
                  cities=CITIES, genders=GENDERS, species=species, city=city, gender=gender, q=q)


@app.get("/animals/{pet_id}")
def animal_detail(request: Request, pet_id: int):
    with get_conn() as conn:
        pet = find_pet(conn, pet_id)
    current = request.state.account
    return render(request, "animal_detail.html", title=pet["name"], active="animals",
                  pet=pet, gallery=pet["images"] or [pet["image"]],
                  owns_pet=bool(current and current["email"] == pet["owner_email"]))


@app.get("/api/pets")
def api_pets(species: str = "", city: str = "", gender: str = "", q: str = ""):
    return [public_pet(p) for p in filtered_pets(species, city, gender, q)]


def public_pet(pet: dict) -> dict:
    return {key: value for key, value in pet.items() if key not in ("owner_email", "adopter_email")}


@app.post("/api/pets", status_code=201)
def create_pet(request: Request, payload: PetCreate):
    current = account(request)
    data = payload.model_dump()
    if data["species"] not in CATEGORIES or data["city"] not in CITIES or data["gender"] not in GENDERS:
        raise HTTPException(422, "Tür, şehir veya cinsiyet geçersiz.")
    if data["image"] != "/static/images/pet-1-1.jpg":
        raise HTTPException(422, "Yalnızca varsayılan görsel destekleniyor.")
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO pets(name,species,breed,age,gender,city,temperament,vaccinated,
               neutered,owner_email,image) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (data["name"], data["species"], data["breed"], data["age"], data["gender"],
             data["city"], data["temperament"], "Bilinmiyor", "Bilinmiyor",
             current["email"], data["image"]),
        )
        return public_pet(find_pet(conn, cur.lastrowid))


@app.get("/listings/new")
def listing_new(request: Request):
    if not request.state.account:
        return redirect("/login?notice=login")
    return render(request, "listing_form.html", title="Yeni İlan", categories=CATEGORIES,
                  cities=CITIES, genders=GENDERS, pet=None)


@app.get("/listings/{pet_id}/edit")
def listing_edit_page(request: Request, pet_id: int):
    current = account(request)
    with get_conn() as conn:
        pet = find_pet(conn, pet_id)
    if pet["owner_email"] != current["email"]:
        raise HTTPException(403, "İlan sahibi olmalısınız.")
    if pet["matched"]:
        raise HTTPException(409, "Kapalı ilan düzenlenemez.")
    return render(request, "listing_form.html", title="İlanı Düzenle", categories=CATEGORIES,
                  cities=CITIES, genders=GENDERS, pet=pet)


@app.post("/listings/new")
@app.post("/listings/{pet_id}/edit")
async def save_listing(
    request: Request, name: str = Form(...), species: str = Form(...), breed: str = Form(...),
    age: str = Form(...), gender: str = Form(...), city: str = Form(...),
    temperament: str = Form(...), vaccinated: str = Form("Bilinmiyor"),
    neutered: str = Form("Bilinmiyor"), remove_photo: int = Form(-1),
    file: Annotated[UploadFile | None, File()] = None, pet_id: int | None = None,
):
    current = account(request)
    name, breed, age, temperament = (v.strip() for v in (name, breed, age, temperament))
    if (not 1 <= len(name) <= 100 or not 1 <= len(breed) <= 100 or not 1 <= len(age) <= 40
            or not 1 <= len(temperament) <= 500 or species not in CATEGORIES or city not in CITIES
            or gender not in GENDERS or vaccinated not in ("Aşılı", "Yok", "Bilinmiyor")
            or neutered not in ("Kısırlaştırılmış", "Kısırlaştırılmamış", "Bilinmiyor")):
        raise HTTPException(422, "İlan bilgileri geçersiz.")
    photos = []
    if pet_id is not None:
        with get_conn() as conn:
            pet = find_pet(conn, pet_id)
        if pet["owner_email"] != current["email"] or pet["matched"]:
            raise HTTPException(403, "Bu ilan düzenlenemez.")
        photos = pet["images"] or [pet["image"]]
        if remove_photo >= 0:
            if remove_photo >= len(photos):
                raise HTTPException(422, "Fotoğraf seçimi geçersiz.")
            photos.pop(remove_photo)
    if file and file.filename:
        photos.append("/media/pets/" + await store_image(file, "pets"))
    if not 1 <= len(photos) <= 5:
        raise HTTPException(422, "Bir ile beş fotoğraf gereklidir.")
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if pet_id is None:
            cur = conn.execute(
                """INSERT INTO pets(name,species,breed,age,gender,city,temperament,vaccinated,neutered,
                   owner_email,image,images) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (name, species, breed, age, gender, city, temperament, vaccinated, neutered,
                 current["email"], photos[0], json.dumps(photos)),
            )
            pet_id = cur.lastrowid
        else:
            pet = find_pet(conn, pet_id)
            if pet["owner_email"] != current["email"] or pet["matched"]:
                raise HTTPException(403, "Bu ilan düzenlenemez.")
            conn.execute(
                """UPDATE pets SET name=?,species=?,breed=?,age=?,gender=?,city=?,temperament=?,
                   vaccinated=?,neutered=?,image=?,images=? WHERE id=?""",
                (name, species, breed, age, gender, city, temperament, vaccinated, neutered,
                 photos[0], json.dumps(photos), pet_id),
            )
    return redirect(f"/animals/{pet_id}")


@app.post("/api/pets/{pet_id}/match")
def match_pet(request: Request, pet_id: int):
    current = account(request)
    with get_conn() as conn:
        pet = find_pet(conn, pet_id)
        if pet["owner_email"] != current["email"]:
            raise HTTPException(403, "İlan sahibi olmalısınız.")
        approved = conn.execute(
            "SELECT id FROM applications WHERE pet_id=? AND status='Onaylandı'", (pet_id,)
        ).fetchall()
        if len(approved) != 1:
            raise HTTPException(409, "Sahiplendirme için tek bir onaylı başvuru gerekli.")
        app_id = approved[0]["id"]
    change_status(request, app_id, "Sahiplendirildi")
    with get_conn() as conn:
        return public_pet(find_pet(conn, pet_id))


@app.delete("/api/pets/{pet_id}", status_code=204)
def delete_pet(request: Request, pet_id: int):
    current = account(request)
    with get_conn() as conn:
        pet = find_pet(conn, pet_id)
        if pet["owner_email"] != current["email"]:
            raise HTTPException(403, "İlan sahibi olmalısınız.")
        if conn.execute("SELECT 1 FROM applications WHERE pet_id=?", (pet_id,)).fetchone():
            raise HTTPException(409, "Başvurusu olan ilan silinemez.")
        conn.execute("DELETE FROM pets WHERE id=?", (pet_id,))


@app.post("/animals/{pet_id}/apply")
def apply_for_pet(request: Request, pet_id: int, note: str = Form(...)):
    current = account(request)
    note = note.strip()
    if not note or len(note) > 2000:
        raise HTTPException(422, "Not 1–2000 karakter olmalıdır.")
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        pet = find_pet(conn, pet_id)
        if pet["owner_email"] == current["email"]:
            raise HTTPException(403, "Kendi ilanınıza başvuramazsınız.")
        if pet["matched"]:
            raise HTTPException(409, "İlan kapalı.")
        try:
            conn.execute("""INSERT INTO applications(pet_id,applicant_email,note,created_at)
                            VALUES(?,?,?,?)""", (pet_id, current["email"], note, int(time.time())))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "Bu ilana zaten başvurdunuz.") from exc
    return redirect("/applications")


def application_rows(conn) -> list[dict]:
    rows = conn.execute(
        """SELECT a.*, p.name AS pet_name,p.species,p.breed,p.age,p.gender,p.city,
                  p.owner_email,u.full_name AS applicant,o.full_name AS owner,
                  CASE WHEN a.status='Sahiplendirildi' THEN u.full_name END AS adopter
           FROM applications a JOIN pets p ON p.id=a.pet_id
           JOIN users u ON u.email=a.applicant_email JOIN users o ON o.email=p.owner_email
           ORDER BY a.id DESC"""
    ).fetchall()
    from datetime import datetime
    result = []
    for row in rows:
        item = dict(row)
        item["date"] = datetime.fromtimestamp(item["created_at"], UTC).strftime("%d.%m.%Y")
        result.append(item)
    return result


def find_application(conn, app_id: int) -> dict:
    for item in application_rows(conn):
        if item["id"] == app_id:
            return item
    raise HTTPException(404, "Başvuru bulunamadı.")


@app.get("/applications")
def applications_page(request: Request):
    current = request.state.account
    with get_conn() as conn:
        rows = application_rows(conn) if current else []
    email = current["email"] if current else ""
    mine = [a for a in rows if a["applicant_email"] == email]
    return render(request, "applications.html", title="Başvurularım", active="applications",
                  pending=[a for a in mine if a["status"] == "Beklemede"],
                  approved=[a for a in mine if a["status"] == "Onaylandı"],
                  rejected=[a for a in mine if a["status"] == "Reddedildi"],
                  adopted=[a for a in mine if a["status"] == "Sahiplendirildi"],
                  given=[a for a in rows if a["owner_email"] == email and a["status"] == "Sahiplendirildi"],
                  incoming=[a for a in rows if a["owner_email"] == email and a["status"] != "Sahiplendirildi"])


def change_status(request: Request, app_id: int, target: str):
    current = account(request)
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = find_application(conn, app_id)
        if item["owner_email"] != current["email"]:
            raise HTTPException(403, "İlan sahibi olmalısınız.")
        required = "Onaylandı" if target == "Sahiplendirildi" else "Beklemede"
        if item["status"] != required:
            raise HTTPException(409, "Geçersiz durum değişikliği.")
        pet = find_pet(conn, item["pet_id"])
        if pet["matched"]:
            raise HTTPException(409, "İlan kapalı.")
        conn.execute("UPDATE applications SET status=? WHERE id=?", (target, app_id))
        if target == "Sahiplendirildi":
            conn.execute("UPDATE pets SET matched=1,adopter_email=? WHERE id=?",
                         (item["applicant_email"], item["pet_id"]))
            conn.execute("""UPDATE applications SET status='Reddedildi'
                            WHERE pet_id=? AND id<>? AND status IN ('Beklemede','Onaylandı')""",
                         (item["pet_id"], app_id))
    return redirect("/applications")


@app.post("/applications/{app_id}/approve")
def approve(request: Request, app_id: int):
    return change_status(request, app_id, "Onaylandı")


@app.post("/applications/{app_id}/reject")
def reject(request: Request, app_id: int):
    return change_status(request, app_id, "Reddedildi")


@app.post("/applications/{app_id}/adopt")
def adopt(request: Request, app_id: int):
    return change_status(request, app_id, "Sahiplendirildi")


@app.post("/applications/{app_id}/cancel")
def cancel(request: Request, app_id: int):
    current = account(request)
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = find_application(conn, app_id)
        if item["applicant_email"] != current["email"]:
            raise HTTPException(403, "Başvuru sahibi olmalısınız.")
        if item["status"] not in ("Beklemede", "Reddedildi"):
            raise HTTPException(409, "Bu başvuru silinemez.")
        conn.execute("DELETE FROM applications WHERE id=?", (app_id,))
    return redirect("/applications")


def chat_access(request: Request, conn, app_id: int) -> dict:
    current = account(request)
    item = find_application(conn, app_id)
    if current["email"] not in (item["owner_email"], item["applicant_email"]):
        raise HTTPException(403, "Sohbet yetkiniz yok.")
    if item["status"] not in ("Onaylandı", "Sahiplendirildi"):
        raise HTTPException(409, "Sohbet henüz açık değil.")
    return item


@app.get("/chat")
def chat_list(request: Request):
    current = request.state.account
    if not current:
        return redirect("/login")
    with get_conn() as conn:
        rows = application_rows(conn)
    chats = [a for a in rows if a["status"] in ("Onaylandı", "Sahiplendirildi")
             and current["email"] in (a["owner_email"], a["applicant_email"])]
    return render(request, "chat_list.html", title="Sohbet", active="chat", chats=chats)


@app.get("/applications/{app_id}/chat")
def chat_page(request: Request, app_id: int):
    with get_conn() as conn:
        item = chat_access(request, conn, app_id)
        rows = conn.execute(
            """SELECT u.full_name AS sender,m.text,m.created_at FROM messages m
               JOIN users u ON u.email=m.sender_email WHERE app_id=? ORDER BY m.id""",
            (app_id,),
        ).fetchall()
    from datetime import datetime
    messages = [{"sender": r["sender"], "text": r["text"],
                 "created_at": datetime.fromtimestamp(r["created_at"], UTC).strftime("%H:%M")}
                for r in rows]
    return render(request, "chat.html", title="Sohbet", active="chat", app=item, messages=messages)


@app.post("/applications/{app_id}/chat")
def send_chat(request: Request, app_id: int, text: str = Form(...)):
    current = account(request)
    text = text.strip()
    if not text or len(text) > 4000:
        raise HTTPException(422, "Mesaj 1–4000 karakter olmalıdır.")
    with get_conn() as conn:
        chat_access(request, conn, app_id)
        conn.execute("INSERT INTO messages(app_id,sender_email,text,created_at) VALUES(?,?,?,?)",
                     (app_id, current["email"], text, int(time.time())))
    return redirect(f"/applications/{app_id}/chat")


@app.get("/about")
def about(request: Request):
    return render(request, "about.html", title="Hakkımızda", active="about")


@app.get("/aquarium")
@app.get("/donate")
def aquarium(request: Request):
    current = request.state.account
    count = 0
    equipped = []
    if current:
        with get_conn() as conn:
            count = conn.execute(
                "SELECT count(*) FROM pets WHERE matched=1 AND (owner_email=? OR adopter_email=?)",
                (current["email"], current["email"]),
            ).fetchone()[0]
            equipped = [r[0] for r in conn.execute("SELECT item_id FROM equipped_items WHERE email=?",
                                                   (current["email"],))]
    return render(request, "donate.html", title="Akvaryum", active="aquarium", fish_count=count,
                  balance=current["balance"] if current else 0,
                  tank_light=current["tank_light"] if current else 0,
                  tank_decor=current["tank_decor"] if current else "", equipped=equipped)


@app.post("/aquarium/save")
def save_aquarium(request: Request, light: int = Form(0), decor: str = Form("")):
    current = account(request)
    if light not in range(4) or (decor and decor not in DECOR_FILES):
        raise HTTPException(422, "Akvaryum seçimi geçersiz.")
    with get_conn() as conn:
        conn.execute("UPDATE users SET tank_light=?,tank_decor=? WHERE email=?",
                     (light, decor, current["email"]))
    return {"status": "ok"}


@app.get("/donate/pay")
def donate_page(request: Request):
    return render(request, "donate_pay.html", title="Puan Simülasyonu", active="aquarium")


@app.post("/donate/pay")
def donate_simulation(request: Request, amount: int = Form(...)):
    current = account(request)
    if amount not in (50, 100, 150, 300, 500, 750):
        raise HTTPException(422, "Paket geçersiz.")
    with get_conn() as conn:
        conn.execute("UPDATE users SET balance=balance+? WHERE email=?", (amount // 10, current["email"]))
    return redirect("/donate")


@app.get("/shop")
def shop(request: Request):
    current = request.state.account
    purchases = []
    equipped = []
    if current:
        with get_conn() as conn:
            purchases = [r[0] for r in conn.execute(
                "SELECT item_id FROM purchases WHERE email=? ORDER BY id DESC", (current["email"],)
            )]
            equipped = [r[0] for r in conn.execute("SELECT item_id FROM equipped_items WHERE email=?",
                                                   (current["email"],))]
    return render(request, "shop.html", title="Süs Mağazası", active="aquarium",
                  balance=current["balance"] if current else 0, shop_items=SHOP_ITEMS,
                  purchases=purchases, equipped=equipped)


@app.post("/shop/{item_id}/buy")
def buy_item(request: Request, item_id: int):
    current = account(request)
    item = next((i for i in SHOP_ITEMS if i["id"] == item_id), None)
    if not item:
        raise HTTPException(404, "Ürün bulunamadı.")
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM purchases WHERE email=? AND item_id=?",
                        (current["email"], item_id)).fetchone():
            raise HTTPException(409, "Bu ürün zaten satın alınmış.")
        cur = conn.execute("UPDATE users SET balance=balance-? WHERE email=? AND balance>=?",
                           (item["price"], current["email"], item["price"]))
        if not cur.rowcount:
            raise HTTPException(409, "Puan yetersiz.")
        conn.execute("INSERT INTO purchases(email,item_id,created_at) VALUES(?,?,?)",
                     (current["email"], item_id, int(time.time())))
    return redirect("/shop")


@app.post("/shop/{item_id}/equip")
def equip_item(request: Request, item_id: int):
    current = account(request)
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM purchases WHERE email=? AND item_id=?",
                            (current["email"], item_id)).fetchone():
            raise HTTPException(403, "Önce ürünü satın almalısınız.")
        removed = conn.execute("DELETE FROM equipped_items WHERE email=? AND item_id=?",
                               (current["email"], item_id)).rowcount
        if not removed:
            conn.execute("INSERT INTO equipped_items VALUES(?,?)", (current["email"], item_id))
    return redirect("/shop")


@app.get("/login")
def login_page(request: Request):
    return render(request, "login.html", title="Giriş Yap", active="")


@app.post("/login")
def login(request: Request, email: str = Form(...), password: str = Form(...)):
    key = email.strip().lower()
    now = int(time.time())
    ip = request.client.host if request.client else "unknown"
    buckets = ["ip:" + token_hash(ip), "email:" + token_hash(key)]
    with get_conn() as conn:
        conn.execute("DELETE FROM login_attempts WHERE created_at<?", (now - 900,))
        for bucket, limit in zip(buckets, (30, 10), strict=True):
            count = conn.execute("SELECT count(*) FROM login_attempts WHERE bucket=?", (bucket,)).fetchone()[0]
            if count >= limit:
                raise HTTPException(429, "Çok fazla giriş denemesi. Daha sonra tekrar deneyin.")
        row = conn.execute("SELECT password_hash,email_verified FROM users WHERE email=?", (key,)).fetchone()
    if len(password) > 128 or not row or not verify_password(password, row["password_hash"]):
        with get_conn() as conn:
            conn.executemany("INSERT INTO login_attempts(bucket,created_at) VALUES(?,?)",
                             [(bucket, now) for bucket in buckets])
        return templates.TemplateResponse(request, "login.html",
            {"title": "Giriş Yap", "user": None, "error": "E-posta veya şifre hatalı."}, status_code=400)
    with get_conn() as conn:
        conn.execute("DELETE FROM login_attempts WHERE bucket=?", (buckets[1],))
    if not row["email_verified"]:
        return redirect("/login?notice=verify")
    return start_session(request, key)


@app.get("/register")
def register_page(request: Request):
    return render(request, "register.html", title="Kayıt Ol", active="", presets=PRESET_AVATARS, cities=CITIES)


@app.post("/register")
def register(request: Request, full_name: str = Form(...), email: str = Form(...),
             city: str = Form(...), password: str = Form(...), avatar_choice: str = Form("")):
    key = email.strip().lower()
    name = full_name.strip()
    if (not 1 <= len(name) <= 100 or any(c in name for c in "/?#\\\r\n") or
            not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", key) or len(key) > 254 or
            city not in CITIES or not 12 <= len(password) <= 128):
        return templates.TemplateResponse(request, "register.html",
            {"title": "Kayıt Ol", "user": None, "presets": PRESET_AVATARS, "cities": CITIES,
             "error": "Bilgileri kontrol edin. Şifre 12–128 karakter olmalıdır."}, status_code=400)
    if key == os.getenv("ADMIN_EMAIL", "").strip().lower():
        raise HTTPException(403, "Bu adres yönetici kurulumu için ayrılmıştır.")
    try:
        with get_conn() as conn:
            verify = mail_enabled()
            conn.execute("""INSERT INTO users(email,full_name,password_hash,city,avatar,created_at,email_verified)
                            VALUES(?,?,?,?,?,?,?)""",
                         (key, name, hash_password(password), city,
                          avatar_choice if avatar_choice in PRESET_AVATARS else PRESET_AVATARS[0],
                          int(time.time()), int(not verify)))
    except sqlite3.IntegrityError:
        return templates.TemplateResponse(request, "register.html",
            {"title": "Kayıt Ol", "user": None, "presets": PRESET_AVATARS, "cities": CITIES,
             "error": "E-posta veya ad zaten kayıtlı."}, status_code=409)
    if verify:
        issue_account_mail(key, "verify")
        return redirect("/login?notice=verify")
    return start_session(request, key)


def issue_account_mail(email: str, purpose: str) -> None:
    if not mail_enabled():
        return
    token = secrets.token_urlsafe(32)
    with get_conn() as conn:
        conn.execute("DELETE FROM account_tokens WHERE email=? AND purpose=?", (email, purpose))
        conn.execute("INSERT INTO account_tokens VALUES(?,?,?,?)",
                     (token_hash(token), email, purpose, int(time.time()) + 1800))
    send_account_mail(email, purpose, token)


@app.get("/forgot-password")
def forgot_page(request: Request):
    return render(request, "account_recovery.html", title="Şifre Kurtarma", mode="forgot")


@app.get("/verify-email/request")
def verify_request_page(request: Request):
    return render(request, "account_recovery.html", title="E-posta Doğrulama", mode="resend")


def request_account_mail(request: Request, email: str, purpose: str):
    key = email.strip().lower()
    now = int(time.time())
    buckets = ["mail-ip:" + token_hash(request.client.host if request.client else "unknown"),
               "mail-email:" + token_hash(key)]
    allowed = True
    with get_conn() as conn:
        conn.execute("DELETE FROM login_attempts WHERE created_at<?", (now - 900,))
        for bucket in buckets:
            if conn.execute("SELECT count(*) FROM login_attempts WHERE bucket=?", (bucket,)).fetchone()[0] >= 5:
                allowed = False
        if allowed:
            conn.executemany("INSERT INTO login_attempts(bucket,created_at) VALUES(?,?)",
                             [(bucket, now) for bucket in buckets])
        row = conn.execute("SELECT email_verified FROM users WHERE email=?", (key,)).fetchone()
    if allowed and row and (purpose != "verify" or not row["email_verified"]):
        issue_account_mail(key, purpose)
    return redirect("/login?notice=mail")


@app.post("/forgot-password")
def forgot_password(request: Request, email: str = Form(...)):
    return request_account_mail(request, email, "reset")


@app.post("/verify-email/request")
def resend_verification(request: Request, email: str = Form(...)):
    return request_account_mail(request, email, "verify")


@app.get("/verify-email")
def verify_email_page(request: Request):
    return render(request, "account_recovery.html", title="E-posta Doğrulama", mode="verify")


@app.get("/reset-password")
def reset_password_page(request: Request):
    return render(request, "account_recovery.html", title="Şifre Sıfırlama", mode="reset")


def consume_account_token(token: str, purpose: str, password: str = ""):
    if len(token) > 128 or not token.isascii():
        raise HTTPException(400, "Bağlantı geçersiz.")
    if purpose == "reset" and not 12 <= len(password) <= 128:
        raise HTTPException(422, "Şifre 12–128 karakter olmalıdır.")
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("""SELECT email FROM account_tokens
                              WHERE token_hash=? AND purpose=? AND expires_at>?""",
                           (token_hash(token), purpose, int(time.time()))).fetchone()
        if not row:
            raise HTTPException(400, "Bağlantı geçersiz veya süresi dolmuş.")
        email = row["email"]
        if purpose == "verify":
            conn.execute("UPDATE users SET email_verified=1 WHERE email=?", (email,))
        else:
            conn.execute("UPDATE users SET password_hash=? WHERE email=?", (hash_password(password), email))
            conn.execute("DELETE FROM sessions WHERE email=?", (email,))
        conn.execute("DELETE FROM account_tokens WHERE email=? AND purpose=?", (email, purpose))


@app.post("/verify-email")
def verify_email(token: str = Form(...)):
    consume_account_token(token, "verify")
    return redirect("/login?notice=verified")


@app.post("/reset-password")
def reset_password(token: str = Form(...), password: str = Form(...)):
    consume_account_token(token, "reset", password)
    return redirect("/login?notice=password")


@app.post("/profile/password")
def change_password(request: Request, current_password: str = Form(...), password: str = Form(...)):
    current = account(request)
    if not 12 <= len(password) <= 128 or len(current_password) > 128:
        raise HTTPException(422, "Şifre 12–128 karakter olmalıdır.")
    if not verify_password(current_password, current["password_hash"]):
        raise HTTPException(403, "Mevcut şifre hatalı.")
    with get_conn() as conn:
        conn.execute("UPDATE users SET password_hash=? WHERE email=?", (hash_password(password), current["email"]))
        conn.execute("DELETE FROM sessions WHERE email=?", (current["email"],))
        conn.execute("DELETE FROM account_tokens WHERE email=? AND purpose='reset'", (current["email"],))
    response = redirect("/login?notice=password")
    response.delete_cookie("petmatch_session", path="/")
    return response


@app.post("/logout")
def logout(request: Request):
    if request.state.session_token:
        with get_conn() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(request.state.session_token),))
    response = redirect("/")
    response.delete_cookie("petmatch_session", path="/")
    response.delete_cookie("petmatch_user", path="/")
    return response


@app.get("/profile")
def profile(request: Request):
    if not request.state.account:
        return redirect("/login")
    return render(request, "profile.html", title="Profilim", days=days_for(request.state.account),
                  presets=PRESET_AVATARS)


@app.post("/profile/preset")
def preset_avatar(request: Request, avatar_choice: str = Form(...)):
    current = account(request)
    if avatar_choice not in PRESET_AVATARS:
        raise HTTPException(422, "Görsel seçimi geçersiz.")
    with get_conn() as conn:
        conn.execute("UPDATE users SET avatar=? WHERE email=?", (avatar_choice, current["email"]))
    return redirect("/profile")


def media_dir(kind: str) -> Path:
    path = DB_PATH.parent / "uploads" / kind
    path.mkdir(parents=True, exist_ok=True)
    return path


async def store_image(file: UploadFile, kind: str) -> str:
    data = await file.read(MAX_IMAGE_BYTES + 1)
    await file.close()
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Görsel en fazla 5 MB olabilir.")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > 16_000_000:
                raise ValueError("Unsupported image")
            image.load()
            image = image.convert("RGB")
            image.thumbnail((2048, 2048))
            name = secrets.token_hex(24) + ".jpg"
            image.save(media_dir(kind) / name, format="JPEG", quality=88)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Geçerli bir JPEG, PNG veya WebP görseli seçin.") from exc
    return name


@app.post("/profile/avatar")
async def upload_avatar(request: Request, file: Annotated[UploadFile, File()]):
    current = account(request)
    name = await store_image(file, "avatars")
    with get_conn() as conn:
        conn.execute("UPDATE users SET avatar=? WHERE email=?",
                     ("/media/avatars/" + name, current["email"]))
    return redirect("/profile")


@app.get("/media/avatars/{name}")
def avatar_media(name: str):
    import re
    if not re.fullmatch(r"[0-9a-f]{48}\.jpg", name):
        raise HTTPException(404)
    path = media_dir("avatars") / name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg")


@app.get("/media/pets/{name}")
def pet_media(name: str):
    if not re.fullmatch(r"[0-9a-f]{48}\.jpg", name):
        raise HTTPException(404)
    path = media_dir("pets") / name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg")


@app.get("/user/{owner_name}")
def public_profile(request: Request, owner_name: str):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE full_name=? COLLATE NOCASE", (owner_name,)).fetchone()
        if not row:
            raise HTTPException(404, "Üye bulunamadı.")
        owner = dict(row)
        count = conn.execute(
            "SELECT count(*) FROM pets WHERE matched=1 AND (owner_email=? OR adopter_email=?)",
            (owner["email"], owner["email"]),
        ).fetchone()[0]
    owner["days"] = days_for(owner)
    return render(request, "user_profile.html", title=owner["full_name"], owner=owner,
                  fish_count=count, tank_light=owner["tank_light"], tank_decor=owner["tank_decor"])


@app.get("/reports")
def reports_page(request: Request):
    if not admin(request):
        raise HTTPException(403, "Yönetici yetkisi gerekli.")
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT r.id,a.full_name AS reporter,b.full_name AS reported,r.reason,r.image,r.created_at
               FROM reports r JOIN users a ON a.email=r.reporter_email
               JOIN users b ON b.email=r.reported_email ORDER BY r.id DESC"""
        ).fetchall()
    from datetime import datetime
    reports = []
    for row in rows:
        item = dict(row)
        item["created_at"] = datetime.fromtimestamp(item["created_at"], UTC).strftime("%d.%m.%Y %H:%M")
        item["image"] = f"/reports/attachments/{item['id']}" if item["image"] else ""
        reports.append(item)
    return render(request, "reports.html", title="Raporlar", active="reports", reports=reports)


@app.post("/reports")
async def create_report(request: Request, reported: str = Form(...), reason: str = Form(...),
                        file: Annotated[UploadFile | None, File()] = None):
    current = account(request)
    reason = reason.strip()
    if not reason or len(reason) > 2000:
        raise HTTPException(422, "Neden 1–2000 karakter olmalıdır.")
    with get_conn() as conn:
        target = conn.execute("SELECT email FROM users WHERE full_name=? COLLATE NOCASE", (reported,)).fetchone()
        if not target or target["email"] == current["email"]:
            raise HTTPException(422, "Şikâyet edilen kullanıcı geçersiz.")
        image = await store_image(file, "reports") if file and file.filename else ""
        conn.execute("""INSERT INTO reports(reporter_email,reported_email,reason,image,created_at)
                        VALUES(?,?,?,?,?)""",
                     (current["email"], target["email"], reason, image, int(time.time())))
    return redirect("/chat")


@app.get("/reports/attachments/{report_id}")
def report_attachment(request: Request, report_id: int):
    if not admin(request):
        raise HTTPException(403, "Yönetici yetkisi gerekli.")
    with get_conn() as conn:
        row = conn.execute("SELECT image FROM reports WHERE id=?", (report_id,)).fetchone()
    if not row or not row["image"]:
        raise HTTPException(404)
    path = media_dir("reports") / Path(row["image"]).name
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg")


app.add_middleware(BodyLimit)
