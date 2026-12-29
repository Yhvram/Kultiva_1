import pyotp
import pytest
from app.web import app
from app.database import SessionLocal
from app.models import User
from app.security import create_access_token, hash_password

api = "/api/v1/"
dev = api + "developer/"
password = "DemoPassword123"
address = "staff@example.org"


def account(role, email=address):
    with SessionLocal() as db:
        user = User(full_name="Test user", email=email, role=role, password_hash=hash_password(password),
                    mfa_enabled=role == "admin")
        db.add(user)
        db.commit()
        return user.id


def bearer(uid):
    return {"Authorization": "Bearer " + create_access_token(str(uid))}


def post(client, path, **values):
    return client.post(api + path, json=values, headers={"X-CSRF-Token": client.cookies["tt_csrf"]})


def enroll(client, monkeypatch, grants=()):
    uid = account("developer")
    with SessionLocal() as db:
        db.get(User, uid).external_id = "project:google.com:previous"
        db.commit()
    login = dict(email=address, password=password)
    assert client.post(api + "auth/login", json=login).status_code == 403
    with SessionLocal.begin() as db:
        db.get(User, uid).developer_grants = int("farms" in grants) + 2 * int("inquiries" in grants)
    assert client.get("/developer", headers=bearer(uid)).status_code == 401
    assert client.post(api + "auth/login", json=login).json()["mfa_setup_required"]
    assert client.get("/developer").status_code == 403
    assert client.get(dev + "status").status_code == 403
    secret = post(client, "auth/mfa/setup").json()["secret"]
    otp = pyotp.TOTP(secret)
    assert post(client, "auth/mfa/enable", code=otp.now()).status_code == 200
    assert client.get("/developer").status_code == 401
    assert client.post(api + "auth/login", json=login).status_code == 401
    assert client.post(api + "auth/login", json=dict(**login, otp=otp.now())).status_code == 200
    assert client.get("/developer").headers["cache-control"] == "no-store"
    assert client.get("/developer", headers=bearer(uid)).status_code == 401
    return uid


@pytest.mark.parametrize("role", ["farmer", "admin"])
def test_private_console(client, role):
    assert client.get("/developer").status_code == 401
    assert client.get("/app/developer.html").status_code == 404
    assert "/api/v1/developer/status" not in app.openapi()["paths"]
    user = bearer(account(role))
    assert client.get("/app/admin.html").status_code == 401
    assert client.get("/app/admin.html", headers=user).status_code == (200 if role == "admin" else 403)
    for path in ("/developer", dev + "status", dev + "farmers", dev + "inquiries"):
        assert client.get(path, headers=user).status_code == 403
    assert client.get(api + "audit", headers=user).status_code == (403 if role == "farmer" else 200)


def test_developer_reauth_and_controls(client, monkeypatch):
    uid = enroll(client, monkeypatch)
    assert client.get(api + "farms").status_code == 403
    assert client.get(dev + "inquiries").status_code == 403
    assert client.get(api + "admin/accounts").status_code == 403
    policy = client.get(dev + "status").json()["controls"]
    policy.update(maintenance=True, model_version="v2")
    assert client.post(dev + "controls", json=dict(**policy,password=password)).status_code == 403
    assert post(client, "developer/controls", **policy, password="wrong").status_code == 401
    assert post(client, "developer/controls", **policy, password=password).status_code == 200
    assert post(client, "developer/controls", **policy, password=password).status_code == 409
    assert post(client, "profile", full_name="Blocked").status_code == 503
    assert post(client, "auth/signup", email="a@example.org", full_name="A B", password=password).status_code == 503
    log = client.get(api + "audit").text
    assert "developer.controls" in log and password not in log
    policy.update(maintenance=False, revision=2, registration=False, inquiries=False)
    assert post(client, "developer/controls", **policy, password=password).status_code == 200
    assert post(client, "profile", full_name="Updated").status_code == 200
    assert post(client, "auth/signup", email="a@example.org", full_name="A B", password=password).status_code == 503
    assert post(client, "inquiries", email="a@example.org", full_name="A B",
                acres_hundredths=120, plan="digital_twin").status_code == 503
    with SessionLocal.begin() as db:
        db.get(User, uid).developer_grants = None
    assert client.get(dev + "status").status_code == 401


def test_granted_developer_and_farmer_isolation(client, monkeypatch):
    enroll(client, monkeypatch, ["farms", "inquiries"])
    first = account("farmer", "one@example.org")
    other = account("farmer", "two@example.org")
    admin = account("admin", "admin@example.org")
    assert post(client, "admin/farms", name="Forbidden").status_code == 403
    assert client.get(dev + "inquiries").status_code == 200
    assert len(client.get(dev + "farmers").json()) == 2
    farm = post(client, "developer/farms", farm={"name":"West"},password=password).json()["id"]
    assert post(client, "developer/assign", assignment=dict(user_id=first,farm_id=farm),password=password).status_code == 200
    path = api + f"farms/{farm}/crop"
    assert post(client, f"farms/{farm}/crop", crop="Rice").status_code == 403
    assert post(client, "developer/crop", farm_id=farm, change={"crop":"Rice"},password=password).status_code == 200
    assert client.post(path, headers=bearer(other), json={"crop":"Chili"}).status_code == 404
    assert client.post(path, headers=bearer(first), json={"crop":"Maize"}).status_code == 200
    sub = api + f"subscriptions/{first}"
    for user, status in [(None,403),(other,403),(first,200),(admin,200)]:
        headers = bearer(user) if user else {"X-CSRF-Token":client.cookies["tt_csrf"]}
        assert client.post(sub, headers=headers, json={"plan":"automation"}).status_code == status
    assert client.post(api+"profile",headers=bearer(first),json={"full_name":"Test","role":"developer"}).status_code == 422
    assert client.post(api+f"admin/memberships/{farm}/{first}/remove",headers=bearer(admin),json={}).status_code==200
    assert client.get(api+f"farms/{farm}",headers=bearer(first)).status_code==404
    assert "developer." not in client.get(api+"audit",headers=bearer(admin)).text
    assert client.post(api+f"admin/accounts/{admin}",headers=bearer(admin),json={"active":False}).status_code==404
    assert client.post(api+f"admin/accounts/{first}",headers=bearer(admin),json={"active":False}).status_code==200
    assert client.get(api+"auth/me",headers=bearer(first)).status_code==401
