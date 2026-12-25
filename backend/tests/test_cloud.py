from sqlalchemy.exc import OperationalError

from app.config import Settings
from app.database import get_db
from app.main import app


def test_provider_url():
    uri = "test:p%40ss@db.invalid/test?sslmode=require&channel_binding=require"
    for scheme in ("postgresql", "postgres", "postgresql+psycopg"):
        assert Settings(database_url=f"{scheme}://{uri}").database_url == "postgresql+psycopg://" + uri


def test_readiness(client):
    assert client.get("/health/ready").json() == {"status": "ready"}

    class Offline:
        def execute(self, query):
            raise OperationalError("private error", {}, Exception())

    app.dependency_overrides[get_db] = Offline
    try:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert "private" not in response.text
        assert client.get("/health").status_code == 200
    finally:
        app.dependency_overrides.pop(get_db)


def test_production_requires_customer_mail():
    import pytest
    for extra in [{}, {"resend_api_key": "test", "mail_test_recipient": "a@example.org"},
                  {"resend_api_key": "test", "smtp_sender": "onboarding@resend.dev"}]:
        with pytest.raises(RuntimeError):
            Settings(_env_file=None, environment="production", **extra).check_release_mail()
    Settings(_env_file=None, environment="production", resend_api_key="test",
             smtp_sender="support@example.org").check_release_mail()


def test_validation_redaction_and_limits(client, monkeypatch):
    from app import main, limits
    monkeypatch.setattr(main.settings, "environment", "production")
    monkeypatch.setattr(main, "writes", limits.WriteLimiter())
    monkeypatch.setattr(limits, "monotonic", lambda: 100)
    for i in range(10):
        response = client.post("/api/v1/auth/signup", json={"password": "private"})
        assert response.status_code == 422 and "private" not in response.text
    assert client.post("/api/v1/auth/signup", json={}).status_code == 429
    assert client.get("/health/ready").status_code == 200
    monkeypatch.setattr(limits, "monotonic", lambda: 161)
    assert client.post("/api/v1/auth/signup", json={}).status_code == 422
