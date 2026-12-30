from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.audit import record_audit
from app.controls import writable
from app.database import get_db
from app.dependencies import require_admin
from app.models import AccountLink, Farm, FarmMembership, User
from app.schemas import FarmCreate, FarmResponse, MembershipCreate, UserCreate, UserResponse
from app.security import hash_password

router = APIRouter(prefix="/admin", tags=["administrator"])


@router.post("/users", response_model=UserResponse, status_code=201, dependencies=[Depends(writable)])
def create_farmer(payload: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    try:
        password_hash = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    user = User(email=email, contact_phone=payload.contact_phone, full_name=payload.full_name, password_hash=password_hash, role="farmer")
    db.add(user)
    db.flush()
    record_audit(db, admin, "user.created", "user", user.id, f"Created farmer account {email}")
    db.commit()
    db.refresh(user)
    return user


@router.post("/farms", response_model=FarmResponse, status_code=201, dependencies=[Depends(writable)])
def create_farm(payload: FarmCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    farm = Farm(name=payload.name, location=payload.location, monitor_id=admin.id)
    db.add(farm)
    db.flush()
    record_audit(db, admin, "farm.created", "farm", farm.id, payload.name)
    db.commit()
    db.refresh(farm)
    return farm


@router.post("/memberships", status_code=201, dependencies=[Depends(writable)])
def assign_farmer(payload: MembershipCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return assign_membership(payload, db, admin, scoped=True)


def assign_membership(payload, db, admin, *, scoped):
    user = db.get(User, payload.user_id)
    farm = db.get(Farm, payload.farm_id)
    link = db.get(AccountLink, payload.user_id)
    if farm and scoped and farm.monitor_id != admin.id:
        raise HTTPException(404, "Farm not found")
    if (user is None or not user.is_active or user.role != "farmer" or farm is None
            or (link and link.pending)):
        raise HTTPException(status_code=404, detail="Farmer or farm not found")
    existing = db.scalar(select(FarmMembership).where(
        FarmMembership.user_id == payload.user_id,
        FarmMembership.farm_id == payload.farm_id,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Farmer is already assigned to this farm")
    membership = FarmMembership(user_id=user.id, farm_id=farm.id)
    db.add(membership)
    record_audit(db, admin, "farm.membership.created", "farm_membership", f"{user.id}:{farm.id}")
    db.commit()
    return {"message": "Farmer assigned to farm"}


@router.get("/farms", response_model=list[FarmResponse])
def list_all_farms(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return db.scalars(select(Farm).where(Farm.monitor_id == admin.id).order_by(Farm.id)).all()


def active_farmers():
    pending = select(AccountLink.user_id).where(AccountLink.pending.is_(True))
    return select(User).where(
        User.role == "farmer", User.is_active.is_(True), User.id.not_in(pending)
    )


@router.get("/users", response_model=list[UserResponse], response_model_exclude_none=True)
def list_farmers(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return db.scalars(active_farmers().order_by(User.full_name, User.id)).all()


@router.get("/memberships", response_model=list[MembershipCreate])
def list_memberships(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    return list(db.scalars(select(FarmMembership).join(User).join(Farm, Farm.id == FarmMembership.farm_id).where(
        Farm.monitor_id == admin.id,
        User.role == "farmer", User.is_active.is_(True)
    ).order_by(FarmMembership.id)))
