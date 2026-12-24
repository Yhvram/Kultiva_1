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
    assert purpose == "verify"
    complete = dict(purpose=purpose, token=token, password=LOGIN["password"])
    assert client.post(AUTH + "complete-link", json={**complete, "purpose": "reset"}).status_code == 400
    assert client.post(AUTH + "complete-link", json=complete).status_code == 200
    assert client.post(AUTH + "complete-link", json=complete).status_code == 400
    assert client.post(AUTH + "login", json=LOGIN).status_code == 200
    for addr in [email, email, "unknown@example.org"]:
        assert client.post(AUTH + "request-link", json=dict(email=addr, purpose="reset")).status_code == 202
    assert len(outbox) == 1
    reset = dict(purpose="reset", token=outbox[0][2], password="ChangedExample456")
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
    data = dict(token=outbox[0][2], purpose="verify", password=LOGIN["password"])
    assert client.post(AUTH + "complete-link", json=data).status_code == 400
    assert client.post(AUTH + "login", json=LOGIN).status_code == 403
    client.post(AUTH + "request-link", json=dict(email=LOGIN["email"], purpose="verify"))
    assert len(outbox) == 2
