import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.controls import controls, registration_open, writable
from app.routers.accounts import issue, send_code
from app.database import get_db
from app.dependencies import require_admin
from app.models import AccountLink, PricingInquiry, User
from app.security import hash_password, verify_password

router = APIRouter(tags=["Registration and pricing"])


class Contact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160, pattern=r"^[^\x00]+$")]
    email: EmailStr = Field(max_length=255)


class Signup(Contact):
    # Older clients can still register without a handle.
    username: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_]{3,30}$")] | None = None
    password: str = Field(min_length=12, max_length=128)


# Decimal strings keep the browser and API on the same conversion factor and bounds.
AREA_POLICY = {
    "ac": {"factor": "1", "min": "0.1", "max": "1000000", "places": 2},
    "ha": {"factor": "2.4710538147", "min": "0.1", "max": "404685.64224", "places": 5},
    "sqyd": {"factor": "1", "divisor": "4840", "min": "0.1", "max": "4840000000", "places": 5},
    "gunta": {"factor": "1", "divisor": "40", "min": "0.1", "max": "40000000", "places": 5},
    "sqft": {"factor": "1", "divisor": "43560", "min": "0.1", "max": "43560000000", "places": 5},
    "cent": {"factor": "1", "divisor": "100", "min": "0.1", "max": "100000000", "places": 5},
}


class Inquiry(Contact):
    area: str | None = Field(default=None, max_length=32)
    area_unit: Literal["ac", "ha", "sqyd", "gunta", "sqft", "cent"] | None = None
    acres_hundredths: int = Field(strict=True, ge=0, le=100_000_000)
    plan: Literal["digital_twin", "automation"]
    message: str = Field(default="", max_length=1500, pattern=r"^[^\x00]*$")

    @model_validator(mode="after")
    def check_area(self):
        if self.area is None and self.area_unit is None:
            if not self.acres_hundredths:
                raise ValueError("Invalid area")
            return self  # Older clients send only whole hundredths.
        if not self.area_unit or not self.area or not re.fullmatch(r"(?:[0-9]+(?:[.][0-9]*)?|[.][0-9]+)", self.area):
            raise ValueError("Invalid area")
        rule = AREA_POLICY[self.area_unit]
        amount = Decimal(self.area)
        if len(self.area.partition(".")[2]) > rule["places"] or not Decimal(rule["min"]) <= amount <= Decimal(rule["max"]):
            raise ValueError("Area outside range or precision")
        units = (amount * Decimal(rule["factor"]) * 100 / Decimal(rule.get("divisor", "1"))).quantize(Decimal(1), ROUND_HALF_UP)
        if units != self.acres_hundredths:
            raise ValueError("Inconsistent estimate basis")
        return self


@router.post("/auth/signup", status_code=201)
def signup(payload: Signup, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    registration_open(db)
    try:
        hashed = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    user = User(full_name=payload.full_name, username=payload.username, email=payload.email.lower(),
                password_hash=hashed, role="farmer")
    verify_email = settings.mail_enabled_for(user.email)
    if not verify_email and (settings.environment.lower() == "production" or settings.mail_enabled):
        raise HTTPException(503, "Email verification is unavailable for this address.")
    issued = None
    db.add(user)
    try:
        db.flush()
        if verify_email:
            issued = issue(db, user, "verify", pending=True)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        existing = db.scalar(select(User).where(User.email == payload.email.lower()).with_for_update())
        link = db.get(AccountLink, existing.id) if existing else None
        if (link and link.pending and existing.is_active and existing.has_password
                and existing.role == "farmer" and verify_password(payload.password, existing.password_hash)):
            issued = issue(db, existing, "verify")
            db.commit()
            send_code(existing.email, issued)
            return {"verification_required": True, "message": "Check your email to verify your account before signing in."}
        if existing:
            raise HTTPException(409, "Account already exists. Please log in.") from exc
        if payload.username and db.scalar(select(User.id).where(
            func.lower(User.username) == payload.username.lower()
        )):
            raise HTTPException(409, "Username already taken. Choose another.") from exc
        raise HTTPException(409, "Unable to register this email. Try signing in.") from exc
    if verify_email:
        send_code(user.email, issued)
        return {"verification_required": True, "message": "Check your email to verify your account before signing in."}
    return {"message": "Account created. Sign in to continue."}


# Illustrative monthly INR rates per acre, expressed in paise.
RATES = {"digital_twin": 10000, "automation": 25000}


@router.get("/pricing")
def pricing():
    return {"area_policy": AREA_POLICY, "rates": RATES, "currency": "INR", "period": "month", "provisional": True}


@router.post("/inquiries", status_code=201)
def inquire(payload: Inquiry, db: Session = Depends(get_db)):
    writable(db)
    if not controls(db).inquiries:
        raise HTTPException(503, "Inquiries are temporarily paused.")
    rate = RATES[payload.plan]
    if payload.area_unit:
        rule = AREA_POLICY[payload.area_unit]
        paise = Decimal(payload.area) * Decimal(rule["factor"]) * rate / Decimal(rule.get("divisor", "1"))
        monthly = int(paise.quantize(Decimal(1), ROUND_HALF_UP))
    else:
        monthly = (payload.acres_hundredths * rate + 50) // 100
    inquiry = PricingInquiry(**payload.model_dump(), rate_paise=rate, monthly_paise=monthly)
    db.add(inquiry)
    db.commit()
    return {"id": inquiry.id, "monthly_paise": monthly}


@router.get("/admin/inquiries", dependencies=[Depends(require_admin)])
def inquiries(before: int | None = Query(None, gt=0), db: Session = Depends(get_db)):
    query = select(PricingInquiry).order_by(PricingInquiry.id.desc()).limit(25)
    if before:
        query = query.where(PricingInquiry.id < before)
    return list(db.scalars(query))
