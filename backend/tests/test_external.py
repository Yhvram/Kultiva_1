import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.routers.external import keys, settings

endpoint = "/api/v1/auth/external"


@pytest.fixture
def credential(monkeypatch):
    for name, value in dict(firebase_project_id="example", firebase_api_key="test",
                            firebase_app_id="test", firebase_google_enabled=True,
                            firebase_phone_enabled=True).items():
        monkeypatch.setattr(settings, name, value)
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(keys, "get_signing_key_from_jwt",
                        lambda token: SimpleNamespace(key=private.public_key()))

    def create(provider="google.com", **overrides):
        now = int(time.time())
        claims = dict(iss="https://securetoken.google.com/example", aud="example",
                      sub="abc", iat=now, exp=now + 3600, auth_time=now,
                      firebase={"sign_in_provider": provider},
                      email="demo@example.com", email_verified=True,
                      phone_number="+16505550123")
        claims.update(overrides)
        return dict(token=jwt.encode(claims, private, algorithm="RS256"),
                    provider=provider, action="signup", full_name="Test Farmer")
    return create


@pytest.mark.parametrize("provider", ["phone", "google.com"])
def test_external_session(client, credential, provider):
    payload = credential(provider)
    first = client.post(endpoint, json={**payload, "action": "login", "full_name": ""})
    assert first.status_code == (200 if provider == "google.com" else 401)
    assert client.post(endpoint, json=payload).status_code == 200
    profile = client.get("/api/v1/auth/me").json()
    assert profile["role"] == "farmer" and profile["external"]
    assert profile["email"] == (None if provider == "phone" else "demo@example.com")
    client.cookies.clear()
    assert client.post(endpoint, json={**payload, "action": "login"}).json()["user"]["id"] == profile["id"]


def test_external_rejections(client, credential):
    for overrides in (dict(aud="other"), dict(email_verified=False), dict(auth_time=1),
                      dict(firebase={"sign_in_provider": "password"})):
        assert client.post(endpoint, json=credential(**overrides)).status_code == 401
    assert client.post("/api/v1/auth/signup", json=dict(full_name="Test Farmer",
                       email="demo@example.com", password="Example12345")).status_code == 201
    assert client.post(endpoint, json=credential()).status_code == 409
    assert client.get("/api/v1/auth/me").status_code == 401


def test_link_existing_farmer(client, credential):
    login = dict(email="demo@example.com", password="Example12345")
    assert client.post("/api/v1/auth/signup", json=dict(**login, full_name="Farm Owner", username="owner1")).status_code == 201
    google = {**credential(), "action": "login"}
    assert client.post(endpoint, json=google).status_code == 409
    link = {**google, "action": "link", "password": login["password"]}
    assert client.post(endpoint, json={**link, "password": "bad"}).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    linked = client.post(endpoint, json=link).json()["user"]
    assert linked["username"] == "owner1"
    assert client.get("/api/v1/auth/me").json()["has_password"]
    client.cookies.clear()
    assert client.post(endpoint, json=google).json()["user"] == linked
    client.cookies.clear()
    assert client.post(endpoint, json=credential(sub="another")).status_code == 403
    assert client.post("/api/v1/auth/login", json=login).json()["user"] == linked


@pytest.mark.parametrize("state", ["admin", "inactive", "mfa", "pending"])
def test_link_protection(client, credential, state):
    from app.database import SessionLocal
    from app.models import User, AccountLink, utcnow
    from app.security import hash_password
    with SessionLocal() as db:
        user = User(email="demo@example.com", full_name="Owner", password_hash=hash_password("Example12345"),
                    role="admin" if state == "admin" else "farmer",
                    is_active=state != "inactive", mfa_enabled=state == "mfa")
        db.add(user)
        db.flush()
        if state == "pending":
            db.add(AccountLink(user_id=user.id, email=user.email, pending=True, issued_at=utcnow()))
        db.commit()
    payload = {**credential(), "action": "link", "password": "Example12345"}
    assert client.post(endpoint, json=payload).status_code == 403
    assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize("role", ["admin","developer"])
def test_google_staff_requires_authenticator(client, credential, role):
    import pyotp
    from app.database import SessionLocal
    from app.models import User
    payload = credential()
    uid = client.post(endpoint,json=payload).json()["user"]["id"]
    with SessionLocal.begin() as db:
        u = db.get(User,uid)
        u.role = role
        u.developer_grants = 2 if role == "developer" else None
    client.cookies.clear()
    assert client.post(endpoint,json=payload).json()["mfa_setup_required"]
    headers = {"X-CSRF-Token":client.cookies["tt_csrf"]}
    secret = client.post("/api/v1/auth/mfa/setup",json={},headers=headers).json()["secret"]
    code = pyotp.TOTP(secret).now()
    assert client.post("/api/v1/auth/mfa/enable",json={"code":code},headers=headers).status_code == 200
    assert client.post(endpoint,json=payload).status_code == 401
    assert client.get("/api/v1/admin/farms").status_code == 401
    assert client.post(endpoint,json={**payload,"otp":code}).status_code == 200
    assert client.get("/api/v1/admin/farms").status_code == 200
