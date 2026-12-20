from fastapi.testclient import TestClient
from app.config import settings
from app.main import app


def test_simulation(monkeypatch, tmp_path):
    api = TestClient(app)
    url = "/api/v1/brain/simulation"
    monkeypatch.setattr(settings, "brain_evaluation_file", None)
    assert api.get(url).json()["irrigation_mm"] == 405
    path = tmp_path / "run.json"
    monkeypatch.setattr(settings, "brain_evaluation_file", path)
    assert api.get(url).status_code == 503
    path.write_text('{"ppo:test/best":{"irr_mm":[100,200],"rel_yield":[0.8,1],"private":"hidden"}}')
    assert api.get(url).json() == dict(source="Imported PPO evaluation", seasons=2,
                                       irrigation_mm=150, relative_yield=0.9)
    path.write_text('{"ppo:test/best":{"irr_mm":[100,200],"rel_yield":[1]}}')
    assert api.get(url).status_code == 503
