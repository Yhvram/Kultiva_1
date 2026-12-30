"""Own profile, farm records and limited administrative operations."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.controls import writable
from app.database import get_db
from app.dependencies import require_admin, staff_or_farmer
from app.models import AccountLink, AuditLog, AuthSession, Farm, FarmMembership, User, utcnow
from app.routers.farms import get_farm, recommendation

router = APIRouter(tags=["Workspace"])
Plan = Literal["digital_twin", "automation"]


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Profile(Change):
    contact_phone: str | None = Field(None, pattern=r"^\+[1-9][0-9]{7,14}$")
    full_name: str = Field(min_length=2, max_length=160, pattern=r"^[^\x00]+$")
    username: str | None = Field(None, pattern=r"^[A-Za-z0-9_]{3,30}$")


class PlanChoice(Change):
    plan: Plan | None


class Crop(Change):
    crop: str | None = Field(None, min_length=1, max_length=100, pattern=r"^[^\x00]+$")


class Active(Change):
    active: bool = Field(strict=True)


@router.post("/profile", dependencies=[Depends(writable)])
def profile(data: Profile, actor: User = Depends(staff_or_farmer), db: Session = Depends(get_db)):
    if "contact_phone" in data.model_fields_set:
        actor.contact_phone = data.contact_phone
    actor.full_name = data.full_name
    if "username" in data.model_fields_set:
        actor.username = data.username
    record_audit(db, actor, "profile.updated", "user", actor.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Username already taken. Choose another.") from None
    return {"contact_phone": actor.contact_phone, "full_name": actor.full_name, "username": actor.username}


def farmer(db, uid):
    user = db.scalar(select(User).where(User.id == uid, User.role == "farmer").with_for_update())
    if not user:
        raise HTTPException(404, "Farmer not found.")
    return user


@router.post("/subscriptions/{user_id}", dependencies=[Depends(writable)])
def set_plan(user_id: int, data: PlanChoice, actor: User = Depends(staff_or_farmer),
             db: Session = Depends(get_db)):
    if actor.role not in ("admin", "developer") and (actor.role != "farmer" or actor.id != user_id):
        raise HTTPException(403, "You cannot change this plan.")
    target = farmer(db, user_id)
    target.subscription_plan = data.plan
    record_audit(db, actor, "subscription.preference", "user", user_id, data.plan or "cleared")
    db.commit()
    return {"plan": data.plan}


def save_crop(db, actor, farm, crop):
    farm.crop = crop
    record_audit(db, actor, "farm.crop.updated", "farm", farm.id)
    db.commit()
    return {"crop": crop}


@router.post("/farms/{farm_id}/crop", dependencies=[Depends(writable)])
def set_crop(data: Crop, farm: Farm = Depends(get_farm), actor: User = Depends(staff_or_farmer),
             db: Session = Depends(get_db)):
    if actor.role == "developer":
        raise HTTPException(403, "Confirm changes in the developer console.")
    return save_crop(db, actor, farm, data.crop)


@router.get("/admin/accounts")
def accounts(actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    query = (
        select(User.id, User.full_name.label("name"), User.is_active.label("active"),
               User.subscription_plan.label("plan"))
        .where(User.role == "farmer", User.id.not_in(select(AccountLink.user_id).where(AccountLink.pending)))
        .order_by(User.id)
    )
    return db.execute(query).mappings().all()


@router.post("/admin/accounts/{user_id}", dependencies=[Depends(writable)])
def set_active(user_id: int, data: Active, actor: User = Depends(require_admin),
               db: Session = Depends(get_db)):
    target = farmer(db, user_id)
    target.is_active = data.active
    if not data.active:
        db.execute(update(AuthSession).where(AuthSession.user_id == target.id,
                   AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
    record_audit(db, actor, "user.enabled" if data.active else "user.disabled", "user", target.id)
    db.commit()
    return {"active": data.active}


@router.post("/admin/memberships/{farm_id}/{user_id}/remove", dependencies=[Depends(writable)])
def remove_assignment(farm_id: int, user_id: int, actor: User = Depends(require_admin),
                      db: Session = Depends(get_db)):
    link = db.scalar(select(FarmMembership).filter_by(farm_id=farm_id, user_id=user_id))
    if not link or db.scalar(select(Farm.monitor_id).where(Farm.id == farm_id)) != actor.id:
        raise HTTPException(404, "Assignment not found.")
    db.delete(link)
    record_audit(db, actor, "farm.membership.removed", "farm_membership", f"{user_id}:{farm_id}")
    db.commit()
    return {"removed": True}


@router.get("/audit")
def audit(before: int | None = None, actor: User = Depends(staff_or_farmer), db: Session = Depends(get_db)):
    if actor.role == "farmer":
        raise HTTPException(403, "Staff only.")
    query = select(AuditLog)
    if actor.role == "admin":
        query = query.where(AuditLog.actor_user_id == actor.id, AuditLog.action.in_([
            "user.created", "user.enabled", "user.disabled", "farm.created", "farm.crop.updated",
            "farm.membership.created", "farm.membership.removed", "subscription.preference"]))
    if before:
        query = query.where(AuditLog.id < before)
    return [dict(id=row.id, at=row.created_at, action=row.action, actor=row.actor_user_id,
                 target=row.target_type, reference=None if row.target_type == "auth_session" else row.target_id,
                 details=row.details if row.action == "developer.controls" else None)
            for row in db.scalars(query.order_by(AuditLog.id.desc()).limit(50))]

def monitored_farm(farm_id: int, actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    farm = db.scalar(select(Farm).where(Farm.id == farm_id, Farm.monitor_id == actor.id))
    if not farm:
        raise HTTPException(404, "Farm not found.")
    return farm


@router.get("/admin/farms/{farm_id}/recommendations")
def monitored_estimate(farm: Farm = Depends(monitored_farm), db: Session = Depends(get_db)):
    return recommendation(farm, db)


@router.post("/admin/farms/{farm_id}/crop", dependencies=[Depends(writable)])
def monitored_crop(data: Crop, farm: Farm = Depends(monitored_farm), actor: User = Depends(require_admin),
                   db: Session = Depends(get_db)):
    return save_crop(db, actor, farm, data.crop)

@router.post("/admin/farms/{farm_id}/delete", dependencies=[Depends(writable)])
def delete_farm(farm_id: int, actor: User = Depends(require_admin), db: Session = Depends(get_db)):
    farm = db.scalar(select(Farm).where(Farm.id == farm_id, Farm.monitor_id == actor.id).with_for_update())
    if not farm:
        raise HTTPException(404, "Assigned farm not found.")
    db.execute(delete(FarmMembership).where(FarmMembership.farm_id == farm.id))
    record_audit(db, actor, "farm.deleted", "farm", farm.id)
    db.delete(farm)
    db.commit()
    return {"deleted": True}
