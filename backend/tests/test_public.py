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
    assert client.get("/api/v1/admin/inquiries").status_code == 404


def test_inquiries(client):
    url = "/api/v1/inquiries"
    assert client.get("/api/v1/admin/inquiries").status_code == 404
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


def test_quote_area_source(client):
    from app.routers.public import Inquiry
    from pydantic import ValidationError
    import pytest

    data = dict(**contact, plan="digital_twin", area_unit="ha", area="1", acres_hundredths=247)
    result = client.post("/api/v1/inquiries", json=data)
    assert result.status_code == 201
    assert result.json()["monthly_paise"] == 24711
    for unit, amount, units in [("ha", "1", 247), ("ha", "10", 2471),
                                ("ha", "404685.64224", 100000000), ("ac", "1000000", 100000000),
                                ("ac", "10", 1000)]:
        Inquiry(**{**data, "area": amount, "area_unit": unit, "acres_hundredths": units})
    for unit, amount, units in [("ha", "0.01", 3), ("ha", "0.00404", 1), ("ha", "0.010001", 2),
                                ("ha", "404685.64225", 100000000), ("ac", "1.234", 123),
                                ("ac", "0", 1), ("ac", "-1", 1), ("ac", "", 1), ("ac", "1e2", 10000),
                                ("ac", "1000000.01", 100000000)]:
        with pytest.raises(ValidationError):
            Inquiry(**{**data, "area": amount, "area_unit": unit, "acres_hundredths": units})


def test_staging_estimate_parity(client, monkeypatch):
    """Exercise real inquiry calculations with the isolated SQLite fixture only."""
    from app.config import settings
    monkeypatch.setattr(settings, "staging_mode", True)
    assert client.get("/health/build").json()["environment"] == "staging"
    rates = client.get("/api/v1/pricing").json()["rates"]
    assert rates == {"digital_twin": 10000, "automation": 25000}
    for unit, samples in [
        ("ha", {"1": 247, "10": 2471, "404685.64224": 100000000}),
        ("gunta", {"1": 3, "1.5": 4, "40": 100}),
        ("sqft", {"1": 0, "43560": 100}),
        ("sqyd", {"1": 0, "4840": 100}),
        ("cent", {"1": 1, "100": 100}),
        ("ac", {"0.1": 10, "0.5": 50, "10": 1000, "1000000": 100000000}),
    ]:
        for amount, basis in samples.items():
            for plan, rate in rates.items():
                result = client.post("/api/v1/inquiries", json=dict(
                    **contact, plan=plan, area_unit=unit, area=amount, acres_hundredths=basis))
                assert result.status_code == 201
                from decimal import Decimal, ROUND_HALF_UP
                factors = {"ha": Decimal("2.4710538147"), "ac": 1}
                divisor = {"sqft": 43560, "sqyd": 4840, "gunta": 40, "cent": 100}.get(unit, 1)
                expected = Decimal(amount) * rate * factors.get(unit, 1) / divisor
                assert result.json()["monthly_paise"] == expected.quantize(Decimal(1), ROUND_HALF_UP)
