import os
import tempfile
from contextlib import ExitStack
from pathlib import Path

import pytest

# Uygulama içe aktarılırken de gerçek veri dizinini kullanma.
_scratch = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = str(Path(_scratch.name) / "startup.sqlite3")


@pytest.fixture
def setup_app(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from src import db, main

    path = tmp_path / "test.sqlite3"
    monkeypatch.setattr(db, "DB_PATH", path)
    monkeypatch.setattr(main, "DB_PATH", path)
    monkeypatch.setenv("ADMIN_EMAIL", "lupi@petmatch.com")
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    monkeypatch.delenv("PUBLIC_ORIGIN", raising=False)
    db.init_db()
    with db.get_conn() as conn:
        for email in ("lucy@petmatch.com", "lupi@petmatch.com"):
            conn.execute("UPDATE users SET password_hash=? WHERE email=?",
                         (db.hash_password("Testing-password-123"), email))
    with ExitStack() as stack:
        def make_client():
            return stack.enter_context(TestClient(main.app))
        yield make_client
