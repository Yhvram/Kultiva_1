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
    assert client.post(endpoint, json={**payload, "action": "login"}).status_code == 401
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
