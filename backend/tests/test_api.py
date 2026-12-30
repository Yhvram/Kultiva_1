import pyotp
from app.database import SessionLocal
from app.models import User, Farm, FarmMembership
from app.security import hash_password, create_access_token


def seed_user(email, role, full_name, *, enrolled=True):
    db = SessionLocal()
    try:
        user = User(email=email, full_name=full_name, password_hash=hash_password("StrongPassword123!"), role=role, mfa_enabled=(role == "admin" and enrolled))
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id
    finally:
        db.close()


def auth_header(user_id):
    return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_farmer_only_sees_assigned_farms(client):
    admin_id = seed_user("admin@example.com", "admin", "Platform Admin")
    farmer_id = seed_user("farmer@example.com", "farmer", "Farmer One")
    db = SessionLocal()
    try:
        assigned = Farm(name="Assigned Farm", location="North")
        unassigned = Farm(name="Other Farm", location="South")
        db.add_all([assigned, unassigned])
        db.flush()
        db.add(FarmMembership(user_id=farmer_id, farm_id=assigned.id))
        db.commit()
        assigned_id = assigned.id
        other_id = unassigned.id
    finally:
        db.close()

    farmer_farms = client.get("/api/v1/farms", headers=auth_header(farmer_id))
    assert farmer_farms.status_code == 200
    assert [farm["id"] for farm in farmer_farms.json()] == [assigned_id]

    forbidden_farm = client.get(f"/api/v1/farms/{other_id}", headers=auth_header(farmer_id))
    assert forbidden_farm.status_code == 404

    admin_farms = client.get("/api/v1/farms", headers=auth_header(admin_id))
    assert admin_farms.status_code == 200
    assert admin_farms.json() == []
    assert client.get(f"/api/v1/farms/{other_id}", headers=auth_header(admin_id)).status_code == 404


def test_farmer_cannot_create_farm(client):
    farmer_id = seed_user("farmer2@example.com", "farmer", "Farmer Two")
    response = client.post(
        "/api/v1/admin/farms",
        json={"name": "Unauthorized Farm", "location": "Somewhere"},
        headers=auth_header(farmer_id),
    )
    assert response.status_code == 403


def test_assignment_directory(client):
    admin = seed_user("staff@example.com", "admin", "Staff")
    farmer = seed_user("grower@example.com", "farmer", "Grower")
    url = "/api/v1/admin/users"
    assert client.get(url, headers=auth_header(farmer)).status_code == 403
    assert client.get(url, headers=auth_header(admin)).json() == [
        dict(id=farmer, email="grower@example.com", full_name="Grower",
             role="farmer", is_active=True)
    ]


def test_phase2_session_and_assignment_workflow(client):
    auth = "/api/v1/auth/"
    admin = "/api/v1/admin/"
    email = "first-admin@example.org"
    seed_user(email, "admin", "Administrator", enrolled=False)

    def post(path, **data):
        return client.post(path, json=data, headers={"X-CSRF-Token": client.cookies["tt_csrf"]})

    password = "StrongPassword123!"
    credentials = dict(email=email, password=password)
    assert client.post(auth + "login", json=credentials).status_code == 200
    key = post(auth + "mfa/setup").json()["secret"]
    totp = pyotp.TOTP(key)
    assert post(auth + "mfa/enable", code=totp.now()).status_code == 200
    assert client.post(auth + "login", json=dict(**credentials, otp=totp.now())).status_code == 200
    assert client.get(auth + "me").json()["role"] == "admin"
    farmer = post(admin + "users", full_name="Farm Owner", email="owner@example.org", password=password)
    assert farmer.status_code == 201
    assigned = post(admin + "farms", name="North").json()
    other = post(admin + "farms", name="South").json()
    assert post(admin + "memberships", user_id=farmer.json()["id"], farm_id=assigned["id"]).status_code == 201
    assert client.get(admin + "memberships").json() == [
        {"user_id": farmer.json()["id"], "farm_id": assigned["id"]}
    ]
    assert post(auth + "logout").status_code == 200
    login = client.post(auth + "login", json=dict(email="owner@example.org", password=password))
    assert login.status_code == 200
    assert client.get(auth + "me").json()["role"] == "farmer"
    assert client.get("/api/v1/farms").json() == [assigned]
    assert client.get(f"/api/v1/farms/{other['id']}").status_code == 404
    assert client.get(admin + "users").status_code == 403
    assert client.get(admin + "memberships").status_code == 403
    assert post(admin + "farms", name="Denied").status_code == 403
