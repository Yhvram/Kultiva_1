from sqlalchemy import select
from app.database import SessionLocal
from app.models import User
from app.security import verify_password

contact = dict(full_name="Farm Owner", email="Owner@example.org")


def test_registration(client):
    url = "/api/v1/auth/signup"
    data = dict(**contact, password="FarmerPassword123")
    assert client.post(url, json={**data, "role": "admin"}).status_code == 422
    assert client.post(url, json=data).status_code == 201
    assert client.post(url, json={**data, "email": contact["email"].lower()}).status_code == 409
    with SessionLocal() as db:
        user = db.scalar(select(User))
        assert user.role == "farmer" and verify_password(data["password"], user.password_hash)
    assert client.post("/api/v1/auth/login", json=dict(email=data["email"], password=data["password"])).status_code == 200
    assert client.get("/api/v1/farms").json() == []
    assert client.get("/api/v1/admin/inquiries").status_code == 403


def test_inquiries(client):
    url = "/api/v1/inquiries"
    assert client.get("/api/v1/admin/inquiries").status_code == 401
    assert client.post(url, json=dict(**contact, acres_hundredths=-1)).status_code == 422
    result = client.post(url, json=dict(**contact, acres_hundredths=125, plan='automation'))
    assert result.status_code == 201
    with SessionLocal() as db:
        from app.models import PricingInquiry
        row = db.get(PricingInquiry, result.json()["id"])
        assert (row.acres_hundredths, row.rate_paise) == (125, 25000)


def test_username(client):
    url = "/api/v1/auth/signup"
    data = dict(**contact, password="FarmerPassword123")
    for invalid in ("xx", "a b", "a"*31, "a@example.org"):
        assert client.post(url, json=dict(**data, username=invalid)).status_code == 422
    assert client.post(url, json=dict(**data, username=" Green_4 ")).status_code == 201
    other = {**data, "email": "another@example.org", "username": "green_4"}
    assert client.post(url, json=other).status_code == 409
    login = client.post("/api/v1/auth/login", json={k: data[k] for k in ("email", "password")})
    assert login.json()["user"]["username"] == "Green_4"
    me = client.get("/api/v1/auth/me").json()
    assert me["username"] == "Green_4" and me["full_name"] == contact["full_name"]
