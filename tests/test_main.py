from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


def test_health() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_filter_and_search() -> None:
    res = client.get("/api/pets?species=Kedi")
    assert res.status_code == 200
    assert all(p["species"] == "Kedi" for p in res.json())

    search = client.get("/api/pets?q=Meraklı")
    assert search.status_code == 200
    assert len(search.json()) >= 1


def test_create_match_and_delete() -> None:
    client.post("/login", data={"email": "lupi@petmatch.com", "password": "123456"})
    created = client.post(
        "/api/pets",
        json={
            "name": "Maviş",
            "species": "Kuş",
            "breed": "Muhabbet",
            "age": "1 Yaş",
            "city": "İzmir",
            "temperament": "Sosyal",
        },
    )
    assert created.status_code == 201
    pet_id = created.json()["id"]

    matched = client.post(f"/api/pets/{pet_id}/match")
    assert matched.status_code == 200
    assert matched.json()["matched"] is True

    deleted = client.delete(f"/api/pets/{pet_id}")
    assert deleted.status_code == 204


def test_not_found() -> None:
    assert client.post("/api/pets/99999/match").status_code == 404
    assert client.delete("/api/pets/99999").status_code == 404


def test_index() -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "Satın Alma, Sahiplen." in res.text


def test_animals_page() -> None:
    res = client.get("/animals?species=Kedi&city=İstanbul&gender=Bilinmiyor")
    assert res.status_code == 200
    assert "Yuva Arayan Dostlar" in res.text


def test_applications_page() -> None:
    res = client.get("/applications")
    assert res.status_code == 200
    assert "Başvurularım" in res.text


def test_about_page() -> None:
    res = client.get("/about")
    assert res.status_code == 200
    assert "Hakkımızda" in res.text


def test_aquarium_page() -> None:
    res = client.get("/aquarium")
    assert res.status_code == 200
    assert "Akvaryum" in res.text


def test_auth_flow() -> None:
    import uuid

    test_email = f"test_{uuid.uuid4().hex[:6]}@petmatch.com"
    reg = client.post(
        "/register",
        data={"full_name": "Ali", "email": test_email, "city": "İstanbul", "password": "123456"},
        follow_redirects=False,
    )
    assert reg.status_code == 303

    login = client.post(
        "/login",
        data={"email": test_email, "password": "123456"},
        follow_redirects=False,
    )
    assert login.status_code == 303
    assert "petmatch_user" in login.cookies

    logout = client.get("/logout", follow_redirects=False)
    assert logout.status_code == 303


def test_animal_detail() -> None:
    res = client.get("/animals/1")
    assert res.status_code == 200
    assert "Kara Kedi" in res.text


def test_reports_admin_only_and_moderation_flow():
    from src.db import get_conn

    # Normal user cannot access /reports
    u_login = client.post(
        "/login",
        data={"email": "beyzagulurhan@gmail.com", "password": "=Rebel242 "},
        follow_redirects=False,
    )
    res_user = client.get("/reports", cookies=u_login.cookies)
    assert res_user.status_code == 403

    # Create a report against a test user
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (email, full_name, password, avatar) VALUES (?, ?, ?, ?)",
            ("baduser@petmatch.com", "Bad User", "123456", "/static/images/avatar-1.png"),
        )
        conn.execute("UPDATE users SET warnings = 0, banned = 0 WHERE email = ?", ("baduser@petmatch.com",))
        cur = conn.execute(
            "INSERT INTO reports (reporter, reported, reason, image, created_at) VALUES (?, ?, ?, ?, ?)",
            ("Lupi", "Bad User", "Test şikayeti", "", "30.12.2026 18:00"),
        )
        report_id = cur.lastrowid
        conn.commit()

    a_login = client.post(
        "/login",
        data={"email": "lupi@petmatch.com", "password": "123456"},
        follow_redirects=False,
    )
    admin_cookies = a_login.cookies

    # Admin can view /reports
    res_admin = client.get("/reports", cookies=admin_cookies)
    assert res_admin.status_code == 200
    assert "Bad User" in res_admin.text

    # 1st and 2nd warnings -> 'Uyarı Verildi'
    for _ in range(2):
        r = client.post(f"/reports/{report_id}/warn", cookies=admin_cookies, follow_redirects=False)
        assert r.status_code == 303
    with get_conn() as conn:
        status = conn.execute("SELECT status FROM reports WHERE id = ?", (report_id,)).fetchone()["status"]
        assert status == "Uyarı Verildi"

    # 3rd warning -> auto-escalates to under_review and blocks login
    r3 = client.post(f"/reports/{report_id}/warn", cookies=admin_cookies, follow_redirects=False)
    assert r3.status_code == 303
    with get_conn() as conn:
        status = conn.execute("SELECT status FROM reports WHERE id = ?", (report_id,)).fetchone()["status"]
        assert "İncelemeye Alındı" in status
    review_login = client.post(
        "/login",
        data={"email": "baduser@petmatch.com", "password": "123456"},
        follow_redirects=False,
    )
    assert review_login.status_code == 403

    # Admin marks review complete -> user can log in again
    r_rev = client.post(f"/reports/{report_id}/review-complete", cookies=admin_cookies, follow_redirects=False)
    assert r_rev.status_code == 303
    ok_login = client.post(
        "/login",
        data={"email": "baduser@petmatch.com", "password": "123456"},
        follow_redirects=False,
    )
    assert ok_login.status_code == 303

    # Direct escalate
    r_esc = client.post(f"/reports/{report_id}/escalate", cookies=admin_cookies, follow_redirects=False)
    assert r_esc.status_code == 303

    # Ban from report & verify login is blocked
    r_ban = client.post(f"/reports/{report_id}/ban", cookies=admin_cookies, follow_redirects=False)
    assert r_ban.status_code == 303
    login_res = client.post(
        "/login",
        data={"email": "baduser@petmatch.com", "password": "123456"},
        follow_redirects=False,
    )
    assert login_res.status_code == 403
