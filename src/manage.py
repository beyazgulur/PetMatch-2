"""Local administration. Run with python -m src.manage."""
import argparse
import getpass
import sqlite3
import time
from pathlib import Path

from src.db import DB_PATH, get_conn, hash_password, init_db
from src.seed import PRESET_AVATARS


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    password = sub.add_parser("set-password")
    password.add_argument("--email", required=True)
    legacy = sub.add_parser("import-legacy-users")
    legacy.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    init_db()
    if args.command == "set-password":
        value = getpass.getpass("Yeni şifre (en az 12 karakter) ")
        if not 12 <= len(value) <= 128 or value != getpass.getpass("Tekrar ") :
            parser.error("Şifre uzunluğu veya doğrulaması geçersiz.")
        with get_conn() as conn:
            email = args.email.strip().lower()
            cur = conn.execute("UPDATE users SET password_hash=? WHERE email=?",
                               (hash_password(value), email))
            if not cur.rowcount:
                parser.error("Kullanıcı bulunamadı.")
            conn.execute("DELETE FROM sessions WHERE email=?", (email,))
            conn.execute("DELETE FROM login_attempts")
        print("Şifre güncellendi. Önceki oturumlar kapatıldı.")
    else:
        if not args.source.is_file() or args.source.resolve() == DB_PATH.resolve():
            parser.error("Ayrı ve mevcut bir eski veritabanı seçin.")
        source = sqlite3.connect(args.source.resolve().as_uri() + "?mode=ro", uri=True)
        source.row_factory = sqlite3.Row
        try:
            rows = source.execute("SELECT email,full_name,city,avatar,days FROM users").fetchall()
        finally:
            source.close()
        imported = skipped = 0
        with get_conn() as conn:
            for row in rows:
                email = str(row["email"]).strip().lower()
                existing = conn.execute("SELECT password_hash FROM users WHERE email=?", (email,)).fetchone()
                if existing:
                    skipped += 1
                    continue
                avatar = row["avatar"] if row["avatar"] in PRESET_AVATARS else PRESET_AVATARS[0]
                try:
                    conn.execute("""INSERT INTO users(email,full_name,password_hash,city,avatar,created_at)
                                    VALUES(?,?,'!disabled',?,?,?)""",
                                 (email, row["full_name"], row["city"], avatar,
                                  int(time.time()) - max(0, int(row["days"]) - 1) * 86400))
                    imported += 1
                except sqlite3.IntegrityError:
                    skipped += 1
        print(f"{imported} kullanıcı aktarıldı, {skipped} çakışma atlandı. Şifreleri yeniden belirleyin.")


if __name__ == "__main__":
    main()
