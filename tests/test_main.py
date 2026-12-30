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
