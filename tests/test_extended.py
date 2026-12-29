import io
import sqlite3
import zipfile

from PIL import Image

from src import main
from src.db import get_conn


def create(client, email="extended@example.com", name="Extended User"):
    return client.post("/register", data={"full_name": name, "email": email, "city": "Ankara",
                                         "password": "Testing-password-123"}, follow_redirects=False)


def csrf(client):
    return {"X-CSRF-Token": main.csrf_value(client.cookies.get("petmatch_session"))}


def test_seed_adoptions_and_turkish_search(setup_app):
    client = setup_app()
    assert client.get("/api/pets", params={"q": "istanbul"}).json()
    with get_conn() as conn:
        assert conn.execute("SELECT count(*) FROM applications WHERE status='Sahiplendirildi'").fetchone()[0] == 8
        rows = main.application_rows(conn)
        assert all(a["adopter"] for a in rows if a["status"] == "Sahiplendirildi")
    assert client.post("/login", data={"email": "lucy@petmatch.com", "password": "Testing-password-123"},
                       follow_redirects=False).status_code == 303
    assert "Sahiplendirdiklerim" in client.get("/applications").text


def test_form_errors_and_health(setup_app, monkeypatch, tmp_path):
    from src import db

    client = setup_app()
    r = client.post("/animals/1/apply", data={"note": "test"}, headers={"Accept": "text/html"},
                    follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    create(client)
    r = client.post("/shop/1/buy", headers={**csrf(client), "Accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/shop?notice=points"
    assert "yeterli puanınız yok" in client.get(r.headers["location"]).text
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "empty.sqlite3")
    client.cookies.clear()
    assert client.get("/health").status_code == 503


def test_listing_photos_ownership_and_equipment(setup_app):
    owner, other = setup_app(), setup_app()
    create(owner)
    create(other, "other@example.com", "Other User")
    image = io.BytesIO()
    Image.new("RGB", (12, 12), "green").save(image, "PNG")
    data = {"name": "Pati", "species": "Kedi", "breed": "Melez", "age": "1 Yaş",
            "gender": "Dişi", "city": "Ankara", "temperament": "Sakin"}
    r = owner.post("/listings/new", data=data, files={"file": ("p.png", image.getvalue(), "image/png")},
                   headers=csrf(owner), follow_redirects=False)
    assert r.status_code == 303
    pet_id = int(r.headers["location"].split("/")[-1])
    assert other.get(f"/listings/{pet_id}/edit").status_code == 403
    assert other.post(f"/listings/{pet_id}/edit", data=data, headers=csrf(other)).status_code == 403
    assert owner.get(f"/listings/{pet_id}/edit").status_code == 200
    assert owner.post(f"/listings/{pet_id}/edit", data={**data, "name": "Pati 2"},
                      headers=csrf(owner), follow_redirects=False).status_code == 303
    assert "Pati 2" in owner.get(f"/animals/{pet_id}").text
    assert owner.post("/donate/pay", data={"amount": 750}, headers=csrf(owner)).status_code == 200
    assert owner.post("/shop/1/buy", headers=csrf(owner), follow_redirects=False).status_code == 303
    assert owner.post("/shop/1/equip", headers=csrf(owner), follow_redirects=False).status_code == 303
    assert "new Set([1])" in owner.get("/aquarium").text
    assert other.post("/shop/1/equip", headers=csrf(other)).status_code == 403


def test_verification_and_password_reset(setup_app, monkeypatch):
    client = setup_app()
    sent = []
    monkeypatch.setattr(main, "mail_enabled", lambda: True)
    monkeypatch.setattr(main, "send_account_mail", lambda email, purpose, token: sent.append((purpose, token)))
    assert create(client).status_code == 303
    assert sent[0][0] == "verify"
    assert client.post("/verify-email", data={"token": sent[0][1]}, follow_redirects=False).status_code == 303
    assert client.post("/verify-email", data={"token": sent[0][1]}).status_code == 400
    assert client.post("/login", data={"email": "extended@example.com", "password": "Testing-password-123"},
                       follow_redirects=False).status_code == 303
    client.cookies.clear()
    client.post("/forgot-password", data={"email": "extended@example.com"}, follow_redirects=False)
    assert sent[-1][0] == "reset"
    assert client.post("/reset-password", data={"token": sent[-1][1], "password": "New-testing-password-456"},
                       follow_redirects=False).status_code == 303
    assert client.post("/reset-password", data={"token": sent[-1][1], "password": "New-testing-password-456"}).status_code == 400


def test_backup_contains_database(setup_app, monkeypatch, tmp_path):
    from src import backup, db

    setup_app()
    monkeypatch.setattr(backup, "DB_PATH", db.DB_PATH)
    archive = backup.create_backup(tmp_path / "backups")
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        snapshot = tmp_path / "restored.sqlite3"
        snapshot.write_bytes(z.read("petmatch.sqlite3"))
    conn = sqlite3.connect(snapshot)
    try:
        assert conn.execute("SELECT count(*) FROM users").fetchone()[0] > 0
    finally:
        conn.close()
