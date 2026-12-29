import io
import os
import re
import subprocess
import sys

from PIL import Image

from src.main import csrf_value


def test_lupi_bootstrap_is_opt_in_and_never_resets_existing(setup_app, monkeypatch):
    from src import db

    setup_app()
    with db.get_conn() as conn:
        conn.execute("UPDATE users SET password_hash='!disabled' WHERE email='lupi@petmatch.com'")
    monkeypatch.setenv("LUPI_BOOTSTRAP_PASSWORD", "Private-test-password-123")
    monkeypatch.setenv("ADMIN_EMAIL", "other@example.com")
    db.bootstrap_lupi_admin()
    with db.get_conn() as conn:
        assert conn.execute("SELECT password_hash FROM users WHERE email='lupi@petmatch.com'").fetchone()[0] == "!disabled"
    monkeypatch.setenv("ADMIN_EMAIL", "lupi@petmatch.com")
    db.bootstrap_lupi_admin()
    monkeypatch.setenv("LUPI_BOOTSTRAP_PASSWORD", "Different-test-password-123")
    db.bootstrap_lupi_admin()
    with db.get_conn() as conn:
        stored = conn.execute("SELECT password_hash FROM users WHERE email='lupi@petmatch.com'").fetchone()[0]
    assert db.verify_password("Private-test-password-123", stored)
    assert not db.verify_password("Different-test-password-123", stored)


def headers(client):
    token = client.cookies.get("petmatch_session")
    return {"X-CSRF-Token": csrf_value(token)} if token else {}


def register(client, name="Test Applicant", email="applicant@example.com"):
    return client.post("/register", headers=headers(client),
                       data={"full_name": name, "email": email, "city": "Ankara",
                             "password": "Testing-password-123"}, follow_redirects=False)


def login(client, email):
    return client.post("/login", data={"email": email, "password": "Testing-password-123"},
                       follow_redirects=False)


def post(client, path, **kwargs):
    return client.post(path, headers=headers(client), follow_redirects=False, **kwargs)


def test_public_pages_and_filters(setup_app):
    client = setup_app()
    assert client.get("/health").json() == {"status": "ok"}
    for path in ("/", "/animals", "/animals/1", "/applications", "/about", "/aquarium", "/donate",
                 "/login", "/register", "/shop", "/user/Lucy%20Green"):
        assert client.get(path).status_code == 200
    assert client.get("/animals/99999").status_code == 404
    pets = client.get("/api/pets", params={"species": "Kedi"}).json()
    assert pets and all(p["species"] == "Kedi" for p in pets)
    assert all("owner_email" not in p and "adopter_email" not in p for p in pets)
    assert client.get("/profile", follow_redirects=False).status_code == 303


def test_authentication_and_csrf(setup_app):
    client = setup_app()
    assert register(client).status_code == 303
    token = client.cookies.get("petmatch_session")
    assert token and len(token) > 32
    page = client.get("/profile").text
    assert re.search(r'name="csrf_token" value="[a-f0-9]{64}"', page)
    assert client.post("/profile/preset", data={"avatar_choice": "/static/images/avatars/avatar-1.jpg"}).status_code == 403
    assert client.post("/logout", headers={**headers(client), "Origin": "https://evil.example"}).status_code == 403
    assert post(client, "/logout").status_code == 303
    client.cookies.set("petmatch_session", token)
    assert client.get("/profile", follow_redirects=False).status_code == 303
    client.cookies.clear()
    client.cookies.set("petmatch_user", "lupi@petmatch.com")
    assert client.get("/reports").status_code == 403
    client.cookies.set("petmatch_session", "forged")
    assert client.get("/profile", follow_redirects=False).status_code == 303


def test_registration_validation(setup_app):
    client = setup_app()
    assert client.post("/register", data={"full_name": "A", "email": "a@example.com",
                                         "city": "Ankara", "password": "123"}).status_code == 400
    assert register(client).status_code == 303
    assert register(client).status_code == 409
    assert client.get("/user/Test%20Applicant").status_code == 200


def test_application_ownership_chat_and_adoption(setup_app):
    applicant, owner, outsider, anonymous = (setup_app() for _ in range(4))
    assert register(applicant).status_code == 303
    assert login(owner, "lucy@petmatch.com").status_code == 303
    assert register(outsider, "Other User", "other@example.com").status_code == 303
    assert post(owner, "/animals/1/apply", data={"note": "self"}).status_code == 403
    assert post(applicant, "/animals/1/apply", data={"note": "I can care for the cat"}).status_code == 303
    assert post(applicant, "/animals/1/apply", data={"note": "duplicate"}).status_code == 409
    from src.db import get_conn
    with get_conn() as conn:
        app_id = conn.execute("SELECT id FROM applications WHERE applicant_email='applicant@example.com'").fetchone()[0]
    path = f"/applications/{app_id}"
    assert anonymous.post(path + "/approve").status_code == 401
    assert post(outsider, path + "/approve").status_code == 403
    assert post(outsider, path + "/cancel").status_code == 403
    assert post(owner, path + "/approve").status_code == 303
    assert outsider.get(path + "/chat").status_code == 403
    assert post(outsider, path + "/chat", data={"text": "no"}).status_code == 403
    assert post(applicant, path + "/chat", data={"text": "Hello"}).status_code == 303
    assert "Hello" in owner.get(path + "/chat").text
    assert post(applicant, path + "/cancel").status_code == 409
    assert post(owner, path + "/adopt").status_code == 303
    assert post(owner, path + "/adopt").status_code == 409
    with get_conn() as conn:
        pet = conn.execute("SELECT matched,adopter_email FROM pets WHERE id=1").fetchone()
        assert pet["matched"] == 1 and pet["adopter_email"] == "applicant@example.com"
    assert post(applicant, "/animals/1/apply", data={"note": "closed"}).status_code == 409


def test_cancel_and_persistence(setup_app):
    client = setup_app()
    register(client)
    assert post(client, "/animals/2/apply", data={"note": "Interested"}).status_code == 303
    from src.db import get_conn, init_db
    init_db()
    with get_conn() as conn:
        app_id = conn.execute("SELECT id FROM applications WHERE applicant_email='applicant@example.com'").fetchone()[0]
    assert post(client, f"/applications/{app_id}/cancel").status_code == 303
    with get_conn() as conn:
        assert conn.execute("SELECT count(*) FROM applications WHERE applicant_email='applicant@example.com'").fetchone()[0] == 0


def test_api_mutations_require_owner(setup_app):
    owner, other, anon = (setup_app() for _ in range(3))
    register(owner)
    register(other, "Other User", "other@example.com")
    payload = {"name": "Pati", "species": "Kedi", "temperament": "Sakin"}
    assert anon.post("/api/pets", json=payload).status_code == 401
    created = owner.post("/api/pets", json=payload, headers=headers(owner))
    assert created.status_code == 201
    pet_id = created.json()["id"]
    assert other.delete(f"/api/pets/{pet_id}", headers=headers(other)).status_code == 403
    assert owner.post(f"/api/pets/{pet_id}/match", headers=headers(owner)).status_code == 409
    assert owner.delete(f"/api/pets/{pet_id}", headers=headers(owner)).status_code == 204


def test_upload_validation_and_private_reports(setup_app):
    user, admin, other = (setup_app() for _ in range(3))
    register(user)
    login(admin, "lupi@petmatch.com")
    register(other, "Other User", "other@example.com")
    bad = user.post("/profile/avatar", headers=headers(user),
                    files={"file": ("evil.jpg", b"<svg></svg>", "image/jpeg")})
    assert bad.status_code == 422
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, "PNG")
    image = buf.getvalue()
    result = user.post("/profile/avatar", headers=headers(user),
                       files={"file": ("a.png", image, "image/png")}, follow_redirects=False)
    assert result.status_code == 303
    from src.db import get_conn
    with get_conn() as conn:
        avatar = conn.execute("SELECT avatar FROM users WHERE email='applicant@example.com'").fetchone()[0]
    assert user.get(avatar).status_code == 200
    report = user.post("/reports", headers=headers(user), data={"reported": "Lucy Green", "reason": "Test"},
                       files={"file": ("a.png", image, "image/png")}, follow_redirects=False)
    assert report.status_code == 303
    with get_conn() as conn:
        report_id = conn.execute("SELECT id FROM reports").fetchone()[0]
    assert other.get(f"/reports/attachments/{report_id}").status_code == 403
    assert admin.get(f"/reports/attachments/{report_id}").status_code == 200
    large = user.post("/profile/avatar", headers=headers(user),
                      files={"file": ("large.jpg", b"x" * (6 * 1024 * 1024 + 1), "image/jpeg")})
    assert large.status_code == 413


def test_aquarium_and_points_are_per_user(setup_app):
    user, other = setup_app(), setup_app()
    register(user)
    register(other, "Other User", "other@example.com")
    assert post(user, "/aquarium/save", data={"light": 2, "decor": "gemi-1.png"}).status_code == 200
    assert post(user, "/aquarium/save", data={"light": 9, "decor": "../x"}).status_code == 422
    assert post(user, "/donate/pay", data={"amount": 750}).status_code == 303
    assert post(user, "/shop/1/buy").status_code == 303
    assert post(other, "/shop/1/buy").status_code == 409
    from src.db import get_conn
    with get_conn() as conn:
        row = conn.execute("SELECT balance,tank_light,tank_decor FROM users WHERE email=?",
                           ("applicant@example.com",)).fetchone()
        assert tuple(row) == (25, 2, "gemi-1.png")


def test_data_survives_new_process(setup_app):
    from src import db

    client = setup_app()
    register(client)
    assert post(client, "/animals/2/apply", data={"note": "Persist"}).status_code == 303
    env = dict(os.environ, DATABASE_PATH=str(db.DB_PATH))
    result = subprocess.run(
        [sys.executable, "-c",
         "from src.db import init_db,get_conn; init_db(); "
         "c=get_conn(); db=c.__enter__(); "
         "print(db.execute(\"SELECT count(*) FROM applications WHERE applicant_email='applicant@example.com'\").fetchone()[0]); c.__exit__(None,None,None)"],
        env=env, capture_output=True, text=True, check=True,
    )
    assert result.stdout.strip() == "1"


def test_login_rate_limit(setup_app):
    client = setup_app()
    for _ in range(10):
        assert client.post("/login", data={"email": "missing@example.com", "password": "wrong"}).status_code == 400
    assert client.post("/login", data={"email": "missing@example.com", "password": "wrong"}).status_code == 429
