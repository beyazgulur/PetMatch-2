from __future__ import annotations

import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("DATABASE_PATH", "petmatch.db"))


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                password TEXT NOT NULL,
                days INTEGER NOT NULL DEFAULT 1,
                city TEXT NOT NULL DEFAULT 'İstanbul',
                avatar TEXT NOT NULL,
                tank_light INTEGER NOT NULL DEFAULT 0,
                tank_decor TEXT NOT NULL DEFAULT '',
                warnings INTEGER NOT NULL DEFAULT 0,
                banned INTEGER NOT NULL DEFAULT 0,
                under_review INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                pet_id INTEGER NOT NULL,
                pet_name TEXT NOT NULL,
                species TEXT NOT NULL,
                breed TEXT NOT NULL,
                age TEXT NOT NULL,
                gender TEXT NOT NULL,
                city TEXT NOT NULL,
                date TEXT NOT NULL,
                note TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Beklemede',
                chat_closed INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id INTEGER NOT NULL,
                sender TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter TEXT NOT NULL,
                reported TEXT NOT NULL,
                reason TEXT NOT NULL,
                image TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Beklemede'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        for col, ddl in [
            ("tank_light", "INTEGER NOT NULL DEFAULT 0"),
            ("tank_decor", "TEXT NOT NULL DEFAULT ''"),
            ("warnings", "INTEGER NOT NULL DEFAULT 0"),
            ("banned", "INTEGER NOT NULL DEFAULT 0"),
            ("under_review", "INTEGER NOT NULL DEFAULT 0"),
        ]:
            try:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")
            except sqlite3.OperationalError:
                pass
        try:
            conn.execute("ALTER TABLE applications ADD COLUMN chat_closed INTEGER NOT NULL DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        try:
            conn.execute("ALTER TABLE reports ADD COLUMN status TEXT NOT NULL DEFAULT 'Beklemede'")
        except sqlite3.OperationalError:
            pass
        conn.commit()
