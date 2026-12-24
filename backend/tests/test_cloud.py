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
