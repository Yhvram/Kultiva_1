from sqlalchemy import select
from app.database import SessionLocal
from app.models import User, AuthSession
from app.security import hash_password


def create_user(email, role="farmer"):
    db = SessionLocal()
    try:
        user = User(email=email, full_name="Test User", password_hash=hash_password("SecurePassword123"), role=role)
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id
    finally:
        db.close()


def test_login_sets_http_only_session_cookies(client):
    create_user("phase3a-farmer@example.com")
    response = client.post("/api/v1/auth/login", json={"email": "phase3a-farmer@example.com", "password": "SecurePassword123"})
    assert response.status_code == 200
    assert response.cookies.get("tt_access")
    assert response.cookies.get("tt_refresh")
    assert response.cookies.get("tt_csrf")
    assert response.json()["user"]["role"] == "farmer"


def test_refresh_rotates_refresh_token(client):
    create_user("refresh@example.com")
    login = client.post("/api/v1/auth/login", json={"email": "refresh@example.com", "password": "SecurePassword123"})
    old_refresh = login.cookies.get("tt_refresh")
    csrf = login.cookies.get("tt_csrf")
    refresh = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert refresh.status_code == 200
    assert refresh.cookies.get("tt_refresh") != old_refresh


def test_logout_revokes_session(client):
    create_user("logout@example.com")
    login = client.post("/api/v1/auth/login", json={"email": "logout@example.com", "password": "SecurePassword123"})
    csrf = login.cookies.get("tt_csrf")
    logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout.status_code == 200
    assert logout.cookies.get("tt_access") is None or logout.cookies.get("tt_access") == ""


def test_admin_must_enroll_mfa_before_admin_routes(client):
    admin_id = create_user("admin-phase3a@example.com", "admin")
    login = client.post("/api/v1/auth/login", json={"email": "admin-phase3a@example.com", "password": "SecurePassword123"})
    assert login.status_code == 200
    assert login.json()["mfa_setup_required"] is True
    response = client.get("/api/v1/admin/farms", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
    assert response.status_code == 403


def test_password_change_revokes_sessions(client):
    create_user("password@example.com")
    login = client.post("/api/v1/auth/login", json={"email": "password@example.com", "password": "SecurePassword123"})
    token = login.json()["access_token"]
    csrf = login.cookies.get("tt_csrf")
    response = client.post(
        "/api/v1/auth/password/change",
        headers={"X-CSRF-Token": csrf},
        json={"current_password": "SecurePassword123", "new_password": "NewSecurePassword456"},
    )
    assert response.status_code == 200
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401


def test_browser_enrollment_and_recovery(client):
    import pyotp

    email = "enroll@example.com"
    create_user(email, "admin")
    login = {"email": email, "password": "SecurePassword123"}
    auth = "/api/v1/auth/"
    old = client.post(auth + "login", json=login).json()["access_token"]
    assert client.get("/api/v1/farms").status_code == 403
    assert client.post(auth + "mfa/setup").status_code == 403
    headers = {"X-CSRF-Token": client.cookies["tt_csrf"]}
    secret = client.post(auth + "mfa/setup", headers=headers).json()["secret"]
    otp = pyotp.TOTP(secret).now()
    enabled = client.post(auth + "mfa/enable", headers=headers, json={"code": otp})
    recovery = enabled.json()["recovery_codes"][0]
    assert client.get("/api/v1/admin/farms", headers={"Authorization": f"Bearer {old}"}).status_code == 401
    assert client.post(auth + "login", json=login).status_code == 401
    assert client.post(auth + "login", json={**login, "otp": recovery}).status_code == 200
    headers = {"X-CSRF-Token": client.cookies["tt_csrf"]}
    assert client.post(auth + "mfa/setup", headers=headers).status_code == 409
    assert client.get("/api/v1/admin/farms").status_code == 200
    assert client.post(auth + "logout", headers=headers).status_code == 200
    assert client.post(auth + "login", json={**login, "otp": recovery}).status_code == 401


def test_failed_mfa_counts_toward_lockout(client, monkeypatch):
    from app.routers import auth
    email = "locked-admin@example.org"
    uid = create_user(email, "admin")
    with SessionLocal() as db:
        db.get(User, uid).mfa_enabled = True
        db.commit()
    monkeypatch.setattr(auth.settings, "login_max_attempts", 2)
    payload = dict(email=email, password="SecurePassword123", otp="000000")
    for status in [401, 401, 429]:
        assert client.post("/api/v1/auth/login", json=payload).status_code == status
