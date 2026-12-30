from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import AccountLink
from app.routers import accounts

AUTH = "/api/v1/auth/"
LOGIN = dict(email="owner@example.org", password="ExamplePassword123")
SIGNUP = dict(**LOGIN, full_name="Test Owner")


@pytest.fixture
def outbox(monkeypatch):
    messages = []
    monkeypatch.setattr(settings, "smtp_host", "mail.invalid")
    monkeypatch.setattr(accounts, "deliver", lambda *args: messages.append(args))
    return messages


def test_email_confirmation_and_recovery(client, outbox):
    assert client.post(AUTH + "signup", json=SIGNUP).status_code == 201
    assert client.post(AUTH + "login", json=LOGIN).status_code == 403
    email, purpose, token = outbox.pop()
    assert purpose == "otp" and token.isdigit() and len(token) == 6
    complete = dict(**LOGIN, code=token)
    assert client.post(AUTH + "complete-link", json=dict(token=token, purpose="reset", password=LOGIN["password"])).status_code == 422
    assert client.post(AUTH + "verify-email", json=complete).status_code == 200
    assert client.post(AUTH + "verify-email", json=complete).status_code == 400
    assert client.post(AUTH + "login", json=LOGIN).status_code == 200
    assert client.post(AUTH + "signup", json=SIGNUP).json()["detail"] == "Account already exists. Please log in."
    for addr in [email, email, "unknown@example.org"]:
        assert client.post(AUTH + "request-link", json=dict(email=addr, purpose="reset")).status_code == 202
    assert len(outbox) == 1
    reset = dict(purpose="reset", token=outbox[0][2], password="ChangedExample456")
    assert client.post(AUTH + "complete-link", json=dict(reset, password=LOGIN["password"])).status_code == 400
    assert client.post(AUTH + "complete-link", json=reset).status_code == 200
    assert client.get(AUTH + "me").status_code == 401
    assert client.post(AUTH + "complete-link", json=reset).status_code == 400
    assert client.post(AUTH + "login", json=LOGIN).status_code == 401
    assert client.post(AUTH + "login", json=dict(email=email, password=reset["password"])).status_code == 200


def test_expiry(client, outbox):
    client.post(AUTH + "signup", json=SIGNUP)
    with SessionLocal() as db:
        link = db.scalar(select(AccountLink))
        assert link.digest != outbox[0][2]
        link.issued_at -= timedelta(hours=1)
        db.commit()
    data = dict(**LOGIN, code=outbox[0][2])
    assert client.post(AUTH + "verify-email", json=data).status_code == 400
    assert client.post(AUTH + "login", json=LOGIN).status_code == 403
    client.post(AUTH + "request-link", json=dict(email=LOGIN["email"], purpose="verify"))
    assert len(outbox) == 2


def test_otp_limit_and_resend(client, outbox):
    client.post(AUTH + "signup", json=SIGNUP)
    code = outbox[0][2]
    request = dict(email=LOGIN["email"], purpose="verify")
    client.post(AUTH + "request-link", json=request)
    assert len(outbox) == 1
    url = AUTH + "verify-email"
    assert client.post(url, json={**LOGIN, "password": "wrong", "code": code}).status_code == 400
    wrong = f"{(int(code) + 1) % 1_000_000:06d}"
    for _ in range(4):
        assert client.post(url, json=dict(**LOGIN, code=wrong)).status_code == 400
    assert client.post(url, json=dict(**LOGIN, code=code)).status_code == 400
    with SessionLocal() as db:
        link = db.scalar(select(AccountLink))
        assert link.otp_attempts == 5 and link.pending
        link.issued_at -= timedelta(minutes=2)
        db.commit()
    client.post(AUTH + "request-link", json=request)
    assert len(outbox) == 2
    assert client.post(url, json=dict(**LOGIN, code=outbox[-1][2])).status_code == 200


def test_resend_https(client, monkeypatch):
    sent = []
    monkeypatch.setattr(settings, "resend_api_key", "example-key")
    monkeypatch.setattr(settings, "smtp_sender", "test@example.org")
    def capture(url, **kwargs):
        assert url == "https://api.resend.com/emails"
        assert kwargs["headers"]["Authorization"] == "Bearer example-key"
        sent.append(kwargs["json"])
        return accounts.httpx.Response(200, request=accounts.httpx.Request("POST", url))
    monkeypatch.setattr(accounts.httpx, "post", capture)
    monkeypatch.setattr(accounts.secrets, "randbelow", lambda _: 42)
    response = client.post(AUTH + "signup", json=SIGNUP)
    assert response.json()["verification_required"] and "000042" not in response.text
    assert sent[0]["to"] == [LOGIN["email"]] and "000042" in sent[0]["text"]


def test_owner_only_delivery(client, outbox, monkeypatch):
    monkeypatch.setattr(settings, "mail_test_recipient", LOGIN["email"].upper())
    other = {**LOGIN, "email": "other@example.org"}
    response = client.post(AUTH + "signup", json={**SIGNUP, **other})
    assert response.status_code == 503
    assert client.post(AUTH + "login", json=other).status_code == 401
    for purpose in ("verify", "reset"):
        request = dict(email=other["email"], purpose=purpose)
        assert client.post(AUTH + "request-link", json=request).status_code == 503
    assert not outbox
    assert client.post(AUTH + "signup", json=SIGNUP).json()["verification_required"]
    assert client.post(AUTH + "login", json=LOGIN).status_code == 403
    assert len(outbox) == 1 and outbox[0][:2] == (LOGIN["email"], "otp")


def test_interrupted_signup_resumes_pending_verification(client, outbox):
    for _ in range(2):
        response = client.post(AUTH + "signup", json=SIGNUP)
        assert response.status_code == 201 and response.json()["verification_required"]
    assert len(outbox) == 1
    assert client.post(AUTH + "verify-email", json={**LOGIN, "code": outbox[0][2]}).status_code == 200

def test_inline_resend_requires_password_and_replaces_code(client, outbox):
    client.post(AUTH + "signup", json=SIGNUP)
    first = outbox[-1][2]
    assert client.post(AUTH + "resend-code", json={**LOGIN, "password":"wrong"}).status_code == 400
    assert client.post(AUTH + "resend-code", json=LOGIN).status_code == 200
    assert client.post(AUTH + "resend-code", json=LOGIN).status_code == 429
    assert len(outbox) == 2
    assert client.post(AUTH + "verify-email", json={**LOGIN, "code":first}).status_code == 400
    assert client.post(AUTH + "login", json=LOGIN).status_code == 403
    assert client.post(AUTH + "verify-email", json={**LOGIN, "code":outbox[-1][2]}).json()["verified"] is True
    assert client.post(AUTH + "verify-email", json={**LOGIN, "code":outbox[-1][2]}).status_code == 400


def test_failed_delivery_keeps_account_pending(client, outbox, monkeypatch):
    monkeypatch.setattr(accounts, "deliver", lambda *args: False)
    assert client.post(AUTH + "signup", json=SIGNUP).status_code == 503
    assert client.post(AUTH + "login", json=LOGIN).status_code == 403


def test_corrected_signup_only_claims_verified_identity(client, outbox):
    from app.models import User

    original = dict(SIGNUP, username="FarmHandle")
    corrected = dict(original, email="correct@example.org")
    for signup in (original, corrected):
        assert client.post(AUTH + "signup", json=signup).status_code == 201
    with SessionLocal() as db:
        assert not any(u.email or u.username for u in db.scalars(select(User)))
    confirm = dict(email=corrected["email"], password=LOGIN["password"], code=outbox[-1][2])
    assert client.post(AUTH+"verify-email", json=confirm).status_code == 200
    assert client.post(AUTH+"verify-email", json=dict(confirm,email=original["email"],code=outbox[0][2])).status_code == 409
    assert client.post(AUTH+"login", json=LOGIN).status_code == 403
