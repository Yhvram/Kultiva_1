from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import User, Farm, FarmMembership
from app.security import hash_password, create_access_token


def seed_user(email, role, full_name):
    db = SessionLocal()
    try:
        user = User(email=email, full_name=full_name, password_hash=hash_password("StrongPassword123!"), role=role, mfa_enabled=(role == "admin"))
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
    assert len(admin_farms.json()) == 2


def test_farmer_cannot_create_farm(client):
    farmer_id = seed_user("farmer2@example.com", "farmer", "Farmer Two")
    response = client.post(
        "/api/v1/admin/farms",
        json={"name": "Unauthorized Farm", "location": "Somewhere"},
        headers=auth_header(farmer_id),
    )
    assert response.status_code == 403
