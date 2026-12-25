import pytest
from scripts import delivery

old = "a" * 40
new = "b" * 40
other = "c" * 40
hook = "https://api.render.com/deploy/srv-test?key=example"


def test_metadata(client, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "render_git_commit", new)
    monkeypatch.setattr(settings, "staging_mode", True)
    response = client.get("/health/build")
    assert response.json() == {"environment":"staging","version":delivery.version(),"commit":new}
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("invalid", ["", "https://other.invalid/deploy/srv-test?key=x",
                                     hook + "&ref=other", hook.replace("srv-test","srv-wrong")])
def test_hook_validation(invalid):
    with pytest.raises(ValueError):
        delivery.validate_target(delivery.STAGING, invalid, "srv-test")


@pytest.mark.parametrize("superseded", [False, True])
def test_post_deploy_failure(monkeypatch, superseded):
    current = [old]
    deployed = []

    def send(url, commit):
        deployed.append(commit)
        current[0] = commit

    def probe(url, commit, environment):
        if commit == new:
            if superseded:
                current[0] = other
            raise RuntimeError("bad release")

    monkeypatch.setattr(delivery, "build", lambda url: {
        "version": delivery.version(), "commit": current[0], "environment":"staging"})
    monkeypatch.setattr(delivery, "trigger", send)
    monkeypatch.setattr(delivery, "smoke", probe)
    with pytest.raises(RuntimeError, match="bad release"):
        delivery.deploy(delivery.STAGING, new, "staging", hook, "srv-test")
    assert deployed == ([new] if superseded else [new, old])


def test_old_production_version(monkeypatch):
    monkeypatch.setattr(delivery, "git", lambda *args: old)
    with pytest.raises(RuntimeError):
        delivery.validate_release(new)
