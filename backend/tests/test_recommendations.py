from datetime import datetime, timedelta, timezone

import pytest

from app.config import settings
from app.database import SessionLocal
from app.models import Farm, FarmMembership, User, PlatformControls
from app.security import create_access_token
from scripts.brain_plan import generate


def observation():
    now = datetime.now(timezone.utc)
    return dict(farm_id=1, source="simulated", model_version="test",
                observed_at=(now - timedelta(minutes=5)).isoformat(),
                expires_at=(now + timedelta(minutes=5)).isoformat(),
                hours_levels=[0, 1, 2, 3, 4, 6, 8], policy="water-only",
                labels=["North", "padding"], zone_mask=[[1, 0]],
                action_mask=[[[1, 0, 0, 0, 0, 1, 0], [0] * 7]])


def test_action_mask():
    with pytest.raises(ValueError, match="Disallowed"):
        generate(observation(), None, lambda *_: [1, 0])


def test_farm_estimates(client, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "brain_plan_dir", tmp_path)
    with SessionLocal() as db:
        db.add_all([Farm(id=1, name="North"), Farm(id=2, name="Other"),
                    User(id=1, email="a@example.org", full_name="Farmer", password_hash="unused")])
        db.flush()
        db.add(FarmMembership(user_id=1, farm_id=1))
        db.commit()
    url = "/api/v1/farms/1/recommendations"
    assert client.get(url).status_code == 401
    client.headers["Authorization"] = "Bearer " + create_access_token("1")
    assert client.get("/api/v1/farms/2/recommendations").status_code == 404
    assert client.get(url).status_code == 503
    plan = generate(observation(), None, lambda *_: [5, 0])
    path = tmp_path / "1.json"
    path.write_text(plan.model_dump_json())
    result = client.get(url)
    assert result.status_code == 200
    assert result.json()["zones"] == [{"zone": "North", "hours": 6}]
    assert result.headers["cache-control"] == "no-store"
    with SessionLocal() as db:
        policy = db.get(PlatformControls, 1)
        policy.model_version = "other"
        db.commit()
        assert client.get(url).status_code == 503
        policy.model_version = plan.model_version
        policy.recommendations = False
        db.commit()
        assert client.get(url).status_code == 503
        policy.recommendations = True
        db.commit()
        assert client.get(url).status_code == 200
    past = datetime.now(timezone.utc) - timedelta(hours=1)
    for change in [dict(farm_id=2), dict(source="live"),
                   dict(observed_at=past, generated_at=past, expires_at=past + timedelta(minutes=10)),
                   dict(zones=plan.zones * 2)]:
        path.write_text(plan.model_copy(update=change).model_dump_json())
        assert client.get(url).status_code == 503
    path.write_text("{")
    assert client.get(url).status_code == 503
