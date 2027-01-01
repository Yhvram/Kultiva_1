"""Operations for explicitly provisioned, MFA-authenticated developers."""
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import settings
from app.controls import controls, writable
from app.database import get_db
from app.dependencies import grant, require_developer
from app.models import AccountLink, AuthSession, Farm, PlatformControls, PricingInquiry, User, utcnow
from app.routers import admin, workspace
from app.routers.auth import check_password_login, check_lock, check_staff_mfa
from app.schemas import FarmCreate, MembershipCreate

router = APIRouter(prefix="/developer", include_in_schema=False)


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(min_length=1, max_length=128)


class Policy(Confirmation):
    revision: int = Field(gt=0)
    maintenance: bool = Field(strict=True)
    registration: bool = Field(strict=True)
    recommendations: bool = Field(strict=True)
    inquiries: bool = Field(strict=True)
    model_version: str | None = Field(None, min_length=1, max_length=128, pattern=r"^[^\x00]+$")


class CreateFarm(Confirmation):
    farm: FarmCreate


class Assign(Confirmation):
    assignment: MembershipCreate


class UpdateCrop(Confirmation):
    farm_id: int = Field(gt=0)
    change: workspace.Crop


def confirm(db, actor, data, permission=None):
    db.refresh(actor, with_for_update=True)
    if permission:
        grant(actor, permission)
        writable(db)
    require_developer(actor)
    if actor.has_password:
        check_password_login(db, actor, data.password)
    else:
        check_lock(actor)
        check_staff_mfa(db, actor, data.password)
    actor.failed_login_attempts = 0
    record_audit(db, actor, "developer.reauthenticated", "user", actor.id)


def policy(row):
    return {key: getattr(row, key) for key in Policy.model_fields if key != "password"}


@router.get("/status")
def status(actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    start = time.perf_counter()
    db.execute(select(1))
    elapsed = round((time.perf_counter() - start) * 1000, 2)
    plans = db.execute(select(User.subscription_plan, func.count()).where(
        User.role == "farmer").group_by(User.subscription_plan))
    directory = settings.brain_plan_dir
    return dict(database="connected", latency_ms=elapsed, version=settings.app_version,
                build=settings.render_git_commit[:12] or "local", environment="staging" if settings.staging_mode else settings.environment,
                has_password=actor.has_password, grants=sorted(actor.granted_permissions),
                subscriptions={plan or "none": total for plan, total in plans},
                controls=policy(controls(db)), plans_available=bool(directory and directory.is_dir()),
                evaluation_available=bool(settings.brain_evaluation_file and settings.brain_evaluation_file.is_file()))


@router.post("/controls")
def change_policy(data: Policy, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    confirm(db, actor, data)
    changes = data.model_dump(exclude={"password", "revision"})
    result = db.execute(update(PlatformControls).where(
        PlatformControls.id == 1, PlatformControls.revision == data.revision
    ).values(**changes, revision=data.revision + 1))
    if result.rowcount != 1:
        raise HTTPException(409, "Settings changed. Refresh and try again.")
    record_audit(db, actor, "developer.controls", "platform", data.revision + 1,
                 data.model_dump_json(exclude={"password"}))
    db.commit()
    return policy(controls(db))


@router.get("/farmers")
def directory(actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    grant(actor, "farms")
    query = admin.active_farmers().with_only_columns(User.id, User.full_name.label("name"))
    return db.execute(query).mappings().all()


@router.post("/farms")
def create(data: CreateFarm, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    confirm(db, actor, data, "farms")
    return admin.create_farm(data.farm, db, actor)


@router.post("/assign")
def assign(data: Assign, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    confirm(db, actor, data, "farms")
    return admin.assign_membership(data.assignment, db, actor, scoped=False)


@router.post("/crop")
def crop(data: UpdateCrop, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    confirm(db, actor, data, "farms")
    farm = db.get(Farm, data.farm_id)
    if not farm:
        raise HTTPException(404, "Farm not found.")
    return workspace.save_crop(db, actor, farm, data.change.crop)


@router.get("/inquiries")
def leads(before: int | None = None, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    grant(actor, "inquiries")
    record_audit(db, actor, "developer.inquiries.read", "inquiries", "list")
    db.commit()
    query = select(PricingInquiry).order_by(PricingInquiry.id.desc()).limit(25)
    if before:
        query = query.where(PricingInquiry.id < before)
    return list(db.scalars(query))


class AdminAccess(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_id: int = Field(gt=0)
    enabled: bool = Field(strict=True)


class Monitor(Confirmation):
    farm_id: int = Field(gt=0)
    admin_id: int | None = Field(default=None, gt=0)


@router.get("/staff-search")
def staff_search(q: str = Query(default="", max_length=160), actor: User = Depends(require_developer),
                 db: Session = Depends(get_db)):
    term = q.strip().lower()
    return db.execute(select(User.id, User.full_name, User.email, User.phone, User.role).where(
        User.role.in_(("farmer", "admin", "developer")),
        User.id.not_in(select(AccountLink.user_id).where(AccountLink.pending)),
        (func.lower(User.full_name).contains(term, autoescape=True) |
         func.lower(User.email).contains(term, autoescape=True))
    ).order_by(User.full_name, User.id)).mappings().all()


@router.post("/admin-access")
def admin_access(data: AdminAccess, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    return change_staff_role(data.user_id, "admin" if data.enabled else "farmer", actor, db)


class DeveloperAccess(BaseModel):
    user_id: int = Field(gt=0)


@router.post("/developer-access")
def developer_access(data: DeveloperAccess, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    return change_staff_role(data.user_id, "developer", actor, db)


def change_staff_role(user_id, role, actor, db):
    writable(db)
    db.refresh(actor, with_for_update=True)
    require_developer(actor)
    user = db.scalar(select(User).where(User.id == user_id).with_for_update())
    if not user or not user.is_active or user.role not in ("farmer", "admin"):
        raise HTTPException(404, "Account unavailable.")
    if user.role == role:
        return {"role": role}
    link = db.get(AccountLink, user.id)
    if role != "farmer" and not user.google_linked and (not user.has_password or not link or link.pending or not link.verified_at
                         or link.email != user.email):
        raise HTTPException(409, "A verified password account is required.")
    if role == "farmer":
        db.execute(update(Farm).where(Farm.monitor_id == user.id).values(monitor_id=None))
    user.role = role
    user.developer_grants = 0 if role == "developer" else None
    if role != "developer":
        user.mfa_enabled = False
        user.mfa_secret_encrypted = user.mfa_recovery_codes = None
    if link:
        link.digest = link.purpose = None
    db.execute(update(AuthSession).where(AuthSession.user_id == user.id,
               AuthSession.revoked_at.is_(None)).values(revoked_at=utcnow()))
    record_audit(db, actor, "staff.access.changed", "user", user.id, role)
    db.commit()
    return {"role": role}


@router.get("/monitors")
def monitors(actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    grant(actor, "farms")
    return db.execute(select(User.id, User.full_name.label("name")).where(
        User.is_active, User.role == "admin").order_by(User.full_name, User.id)).mappings().all()


@router.post("/monitor")
def set_monitor(data: Monitor, actor: User = Depends(require_developer), db: Session = Depends(get_db)):
    confirm(db, actor, data, "farms")
    if data.admin_id is not None and not db.scalar(select(User.id).where(
            User.id == data.admin_id, User.is_active, User.role == "admin").with_for_update()):
        raise HTTPException(404, "Administrator unavailable.")
    farm = db.scalar(select(Farm).where(Farm.id == data.farm_id).with_for_update())
    if not farm:
        raise HTTPException(404, "Farm unavailable.")
    farm.monitor_id = data.admin_id
    record_audit(db, actor, "farm.monitor.changed", "farm", farm.id, str(data.admin_id or "unassigned"))
    db.commit()
    return {"monitor_id": farm.monitor_id}
