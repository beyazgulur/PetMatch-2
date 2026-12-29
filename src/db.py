from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from src.seed import DEFAULT_TANK_DECORS, pets, users

DB_PATH = Path(os.getenv("DATABASE_PATH", "data/petmatch.sqlite3"))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return "$".join(("scrypt", salt.hex(), digest.hex()))


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, salt, expected = stored.split("$")
        if algorithm != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY, full_name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL, city TEXT NOT NULL, avatar TEXT NOT NULL,
                created_at INTEGER NOT NULL, tank_light INTEGER NOT NULL DEFAULT 0,
                tank_decor TEXT NOT NULL DEFAULT '', balance INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES users(email),
                expires_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS pets (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, species TEXT NOT NULL,
                breed TEXT NOT NULL, age TEXT NOT NULL, gender TEXT NOT NULL, city TEXT NOT NULL,
                temperament TEXT NOT NULL, vaccinated TEXT NOT NULL, neutered TEXT NOT NULL,
                owner_email TEXT NOT NULL REFERENCES users(email), image TEXT NOT NULL,
                images TEXT NOT NULL DEFAULT '[]', matched INTEGER NOT NULL DEFAULT 0,
                adopter_email TEXT REFERENCES users(email)
            );
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT, pet_id INTEGER NOT NULL REFERENCES pets(id),
                applicant_email TEXT NOT NULL REFERENCES users(email), note TEXT NOT NULL,
                created_at INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'Beklemede',
                UNIQUE(pet_id, applicant_email)
            );
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
                sender_email TEXT NOT NULL REFERENCES users(email), text TEXT NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT, reporter_email TEXT NOT NULL REFERENCES users(email),
                reported_email TEXT NOT NULL REFERENCES users(email), reason TEXT NOT NULL,
                image TEXT NOT NULL DEFAULT '', created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL REFERENCES users(email),
                item_id INTEGER NOT NULL, created_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS equipped_items (
                email TEXT NOT NULL REFERENCES users(email), item_id INTEGER NOT NULL,
                PRIMARY KEY(email,item_id)
            );
            CREATE TABLE IF NOT EXISTS login_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT, bucket TEXT NOT NULL, created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS login_attempts_bucket ON login_attempts(bucket, created_at);
            CREATE TABLE IF NOT EXISTS account_tokens (
                token_hash TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES users(email),
                purpose TEXT NOT NULL, expires_at INTEGER NOT NULL
            );
        """)
        columns = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
        if "email_verified" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 1")
        conn.execute("INSERT OR REPLACE INTO settings(key,value) VALUES('schema_version','2')")
        if conn.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
            backfill_seed_adoptions(conn)
            return
        import json
        now = int(time.time())
        demo_password = os.getenv("DEMO_PASSWORD", "")
        if demo_password and len(demo_password) < 12:
            raise ValueError("DEMO_PASSWORD must be at least 12 characters")
        by_name = {}
        for i, (email, user) in enumerate(users.items()):
            by_name[str(user["full_name"])] = email
            conn.execute(
                """INSERT INTO users(email,full_name,password_hash,city,avatar,created_at,tank_light,tank_decor)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (email, user["full_name"], hash_password(demo_password) if demo_password else "!disabled",
                 user["city"], user["avatar"], now - int(user["days"]) * 86400,
                 i % 2, DEFAULT_TANK_DECORS[i % len(DEFAULT_TANK_DECORS)]),
            )
        for pet in pets:
            conn.execute(
                """INSERT INTO pets(id,name,species,breed,age,gender,city,temperament,vaccinated,
                   neutered,owner_email,image,images,matched,adopter_email)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (pet.id, pet.name, pet.species, pet.breed, pet.age, pet.gender, pet.city,
                 pet.temperament, pet.vaccinated, pet.neutered, by_name[pet.owner], pet.image,
                 json.dumps(pet.images), int(pet.matched), by_name.get(pet.adopter)),
            )
        conn.execute("INSERT INTO settings VALUES('seeded','1')")
        backfill_seed_adoptions(conn)


def bootstrap_lupi_admin() -> None:
    """Initialize only the disabled seed account explicitly selected as admin."""
    password = os.getenv("LUPI_BOOTSTRAP_PASSWORD", "")
    if not password or os.getenv("ADMIN_EMAIL", "").strip().lower() != "lupi@petmatch.com":
        return
    if not 12 <= len(password) <= 128:
        raise ValueError("LUPI_BOOTSTRAP_PASSWORD must be 12–128 characters")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE email=? AND full_name=?",
            ("lupi@petmatch.com", "Lupi"),
        ).fetchone()
        if row and row["password_hash"] == "!disabled":
            conn.execute(
                "UPDATE users SET password_hash=?, email_verified=1 "
                "WHERE email=? AND full_name=? AND password_hash='!disabled'",
                (hash_password(password), "lupi@petmatch.com", "Lupi"),
            )


def backfill_seed_adoptions(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT 1 FROM settings WHERE key='seed_adoptions_v1'").fetchone():
        return
    for pet in pets:
        if pet.matched and pet.adopter:
            conn.execute(
                """INSERT OR IGNORE INTO applications(pet_id,applicant_email,note,created_at,status)
                   SELECT p.id,p.adopter_email,'Örnek sahiplendirme kaydı.',?,'Sahiplendirildi'
                   FROM pets p WHERE p.id=? AND p.name=? AND p.matched=1
                   AND p.adopter_email IS NOT NULL""",
                (int(time.time()), pet.id, pet.name),
            )
    conn.execute("INSERT INTO settings VALUES('seed_adoptions_v1','1')")
