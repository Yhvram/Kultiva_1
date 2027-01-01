import pyotp
import pytest
from app.web import app
from app.database import SessionLocal
from app.models import User
from app.security import create_access_token, hash_password

api = "/api/v1/"
dev = api + "developer/"
password = "DemoPassword123"
address = "staff@example.org"


def account(role, email=address):
    with SessionLocal() as db:
        user = User(full_name="Test user", email=email, role=role, password_hash=hash_password(password),
                    mfa_enabled=role == "admin")
        db.add(user)
        db.commit()
        return user.id


def bearer(uid):
    return {"Authorization": "Bearer " + create_access_token(str(uid))}


def post(client, path, **values):
    return client.post(api + path, json=values, headers={"X-CSRF-Token": client.cookies["tt_csrf"]})


def enroll(client, monkeypatch, grants=()):
    uid = account("developer")
    with SessionLocal() as db:
        db.get(User, uid).external_id = "project:google.com:previous"
        db.commit()
    login = dict(email=address, password=password)
    assert client.post(api + "auth/login", json=login).status_code == 403
    with SessionLocal.begin() as db:
        db.get(User, uid).developer_grants = int("farms" in grants) + 2 * int("inquiries" in grants)
    assert client.get("/developer", headers=bearer(uid)).status_code == 401
    assert client.post(api + "auth/login", json=login).json()["mfa_setup_required"]
    assert client.get("/developer").status_code == 403
    assert client.get(dev + "status").status_code == 403
    secret = post(client, "auth/mfa/setup").json()["secret"]
    otp = pyotp.TOTP(secret)
    assert post(client, "auth/mfa/enable", code=otp.now()).status_code == 200
    assert client.get("/developer").status_code == 401
    assert client.post(api + "auth/login", json=login).status_code == 401
    assert client.post(api + "auth/login", json=dict(**login, otp=otp.now())).status_code == 200
    assert client.get("/developer").headers["cache-control"] == "no-store"
    assert client.get("/developer", headers=bearer(uid)).status_code == 401
    return uid


@pytest.mark.parametrize("role", ["farmer", "admin"])
def test_private_console(client, role):
    assert client.get("/developer").status_code == 401
    assert client.get("/app/developer.html").status_code == 404
    assert "/api/v1/developer/status" not in app.openapi()["paths"]
    user = bearer(account(role))
    assert client.get("/app/admin.html").status_code == 401
    assert client.get("/app/admin.html", headers=user).status_code == (200 if role == "admin" else 403)
    for path in ("/developer", dev + "status", dev + "farmers", dev + "inquiries"):
        assert client.get(path, headers=user).status_code == 403
    assert client.get(api + "audit", headers=user).status_code == (403 if role == "farmer" else 200)


def test_developer_reauth_and_controls(client, monkeypatch):
    uid = enroll(client, monkeypatch)
    assert client.get(api + "farms").status_code == 200
    assert client.get(dev + "inquiries").status_code == 200
    assert client.get(api + "admin/accounts").status_code == 200
    policy = client.get(dev + "status").json()["controls"]
    policy.update(maintenance=True, model_version="v2")
    assert client.post(dev + "controls", json=dict(**policy,password=password)).status_code == 403
    assert post(client, "developer/controls", **policy, password="wrong").status_code == 401
    assert post(client, "developer/controls", **policy, password=password).status_code == 200
    assert post(client, "developer/controls", **policy, password=password).status_code == 409
    assert post(client, "profile", full_name="Blocked").status_code == 503
    assert post(client, "auth/signup", email="a@example.org", full_name="A B", password=password).status_code == 503
    log = client.get(api + "audit").text
    assert "developer.controls" in log and password not in log
    policy.update(maintenance=False, revision=2, registration=False, inquiries=False)
    assert post(client, "developer/controls", **policy, password=password).status_code == 200
    assert post(client, "profile", full_name="Updated").status_code == 200
    assert post(client, "auth/signup", email="a@example.org", full_name="A B", password=password).status_code == 503
    assert post(client, "inquiries", email="a@example.org", full_name="A B",
                acres_hundredths=120, plan="digital_twin").status_code == 503
    with SessionLocal.begin() as db:
        db.get(User, uid).developer_grants = None
    assert client.get(dev + "status").status_code == 401


def test_granted_developer_and_farmer_isolation(client, monkeypatch):
    enroll(client, monkeypatch, ["farms", "inquiries"])
    first = account("farmer", "one@example.org")
    other = account("farmer", "two@example.org")
    admin = account("admin", "admin@example.org")
    assert post(client, "admin/farms", name="Developer-managed").status_code == 201
    assert client.get(dev + "inquiries").status_code == 200
    assert len(client.get(dev + "farmers").json()) == 2
    farm = post(client, "developer/farms", farm={"name":"West"},password=password).json()["id"]
    assert post(client, "developer/assign", assignment=dict(user_id=first,farm_id=farm),password=password).status_code == 200
    assert client.post(api+f"admin/memberships/{farm}/{first}/remove",headers=bearer(admin),json={}).status_code==404
    assert post(client, "developer/monitor", farm_id=farm, admin_id=admin, password=password).status_code == 200
    path = api + f"farms/{farm}/crop"
    assert post(client, f"farms/{farm}/crop", crop="Rice").status_code == 403
    assert post(client, "developer/crop", farm_id=farm, change={"crop":"Rice"},password=password).status_code == 200
    assert client.post(path, headers=bearer(other), json={"crop":"Chili"}).status_code == 404
    assert client.post(path, headers=bearer(first), json={"crop":"Maize"}).status_code == 200
    sub = api + f"subscriptions/{first}"
    for user, status in [(None,200),(other,403),(first,200),(admin,200)]:
        headers = bearer(user) if user else {"X-CSRF-Token":client.cookies["tt_csrf"]}
        assert client.post(sub, headers=headers, json={"plan":"automation"}).status_code == status
    assert client.post(api+"profile",headers=bearer(first),json={"full_name":"Test","role":"developer"}).status_code == 422
    assert client.post(api+f"admin/memberships/{farm}/{first}/remove",headers=bearer(admin),json={}).status_code==200
    assert client.get(api+f"farms/{farm}",headers=bearer(first)).status_code==404
    assert "developer." not in client.get(api+"audit",headers=bearer(admin)).text
    assert client.post(api+f"admin/accounts/{admin}",headers=bearer(admin),json={"active":False}).status_code==404
    assert client.post(api+f"admin/accounts/{first}",headers=bearer(admin),json={"active":False}).status_code==200
    assert client.get(api+"auth/me",headers=bearer(first)).status_code==401


def test_parcel_monitoring_and_role_changes(client, monkeypatch):
    from app.models import AccountLink, Farm, FarmMembership, utcnow
    enroll(client, monkeypatch, ["farms"])
    grower = account("farmer", "grower@example.org")
    staff = account("farmer", "monitor@example.org")
    with SessionLocal.begin() as db:
        db.add(AccountLink(user_id=staff, email="monitor@example.org", pending=False, verified_at=utcnow(), issued_at=utcnow()))
    submission = dict(district="Guntur", mandal="Test", village="Village", survey="12/3",
                      land_use="Vegetable cultivation", latitude=16.3, longitude=80.4, confirmed=True)
    assert client.post(api+"parcels", headers=bearer(grower), json=submission).status_code == 403
    creator = account("admin", "creator@example.org")
    submission["farmer_id"] = grower
    farm = client.post(api+"parcels", headers=bearer(creator), json=submission).json()["id"]
    results = client.get(dev+"staff-search", params={"q":"monitor@"}).json()
    assert [u["id"] for u in results] == [staff]
    change = dict(user_id=staff, enabled=True)
    assert post(client, "developer/admin-access", **change).status_code == 200
    assert client.get(api+"admin/farms", headers=bearer(staff)).status_code == 403
    assert post(client, "developer/monitor", farm_id=farm, admin_id=staff, password=password).status_code == 200
    with SessionLocal.begin() as db:
        db.get(User, staff).mfa_enabled = True
    visible = client.get(api+"admin/farms", headers=bearer(staff)).json()
    assert len(visible) == 1 and visible[0]["parcel"]["survey"] == "12/3"
    second = dict(submission, survey="14", farmer_id=grower)
    assert client.post(api+"parcels", headers=bearer(grower), json=second).status_code == 403
    assigned = client.post(api+"parcels", headers=bearer(staff), json=second).json()["id"]
    assert client.get(api+f"farms/{assigned}",headers=bearer(grower)).status_code == 200
    assert client.get(api+"admin/farms",headers=bearer(staff)).json()[-1]["monitor_id"] == staff
    assert post(client, "developer/admin-access", **dict(change,enabled=False)).status_code == 200
    with SessionLocal() as db:
        assert db.get(Farm, farm).monitor_id is None
        assert db.query(FarmMembership).filter_by(user_id=grower, farm_id=farm).count() == 1


def test_account_quote_uses_profile_and_groups_surveys(client):
    from app.models import Farm, PricingInquiry
    grower = account("farmer", "quote@example.org")
    headers = bearer(grower)
    profile = {"full_name":"Field Owner", "contact_phone":"+919876543210"}
    assert client.post(api+"profile", headers=headers, json=profile).status_code == 200
    quote = {"acres_hundredths":50, "area":"0.5", "area_unit":"ac", "plan":"digital_twin"}
    assert client.post(api+"account/inquiries", json=quote).status_code == 401
    assert client.post(api+"account/inquiries", headers=headers, json=quote).status_code == 201
    parcel = dict(district="Guntur", mandal="Test", village="Village", survey="3", land_use="Cultivable",
                  latitude=16.3, longitude=80.4, confirmed=True)
    staff = account("admin", "manager@example.org")
    headers = bearer(staff)
    parcel["farmer_id"] = grower
    farm = client.post(api+"parcels", headers=headers, json=dict(parcel,farm_name="North")).json()["id"]
    extra = dict(parcel, farm_id=farm, survey="4")
    for _ in range(2):
        assert client.post(api+"parcels", headers=headers, json=extra).status_code == 200
    other = account("farmer", "other-farm@example.org")
    assert client.post(api+"parcels", headers=bearer(other), json=extra).status_code == 403
    with SessionLocal() as db:
        saved = db.get(Farm, farm)
        assert saved.name == "North" and len(saved.parcel["additional"]) == 1
        lead = db.query(PricingInquiry).one()
        assert (lead.account_id, lead.email, lead.contact_phone) == (grower, "quote@example.org", profile["contact_phone"])
    delete_url = api + f"admin/farms/{farm}/delete"
    assert client.post(delete_url, headers=bearer(other)).status_code == 403
    assert client.post(delete_url, headers=bearer(account("admin","separate@example.org"))).status_code == 404
    assert client.post(delete_url, headers=headers).status_code == 200


def test_developer_promotion_and_filtered_workbook(client, monkeypatch):
    from io import BytesIO
    from zipfile import ZipFile
    from app.models import AccountLink, utcnow

    enroll(client, monkeypatch)
    assert client.get(dev+"reports/enquiries?export=true").status_code == 200
    selected = account("farmer", "report@example.org")
    with SessionLocal.begin() as db:
        db.get(User,selected).full_name = "Report grower"
        db.add(AccountLink(user_id=selected,email="report@example.org",pending=False,verified_at=utcnow(),issued_at=utcnow()))
    assert post(client,"developer/developer-access",user_id=selected).status_code == 200
    with SessionLocal() as db:
        assert db.get(User,selected).developer_grants == 3
    assert client.get(dev+"reports/users?name=Report").json()["total"] == 1
    result = client.get(dev+"reports/users?name=Report&export=true")
    assert "Registered-users_" in result.headers["content-disposition"]
    with ZipFile(BytesIO(result.content)) as workbook:
        strings = workbook.read("xl/sharedStrings.xml")
        assert b"Report grower" in strings and b"Time zone" in strings and b"Test user" not in strings
