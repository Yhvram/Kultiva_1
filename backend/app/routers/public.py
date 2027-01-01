import re
from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.controls import controls, registration_open, writable
from app.routers.accounts import issue, send_code, pending_user
from app.database import get_db
from app.dependencies import staff_or_farmer
from app.models import AccountLink, PricingInquiry, User, utcnow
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


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")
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


class Inquiry(Quote, Contact):
    pass


@router.post("/auth/signup", status_code=201)
def signup(payload: Signup, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    registration_open(db)
    try:
        hashed = hash_password(payload.password)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    email = payload.email.lower()
    verify_email = settings.mail_enabled_for(email)
    if not verify_email and (settings.environment.lower() == "production" or settings.mail_enabled):
        raise HTTPException(503, "Email verification is unavailable for this address.")
    for attempt in range(2):
        if db.scalar(select(User.id).where(User.email == email)):
            raise HTTPException(409, "Account already exists. Please log in.")
        if payload.username and db.scalar(select(User.id).where(func.lower(User.username) == payload.username.lower())):
            raise HTTPException(409, "Username already taken. Choose another.")
        try:
            user = pending_user(db, email) if verify_email else None
            if user is None:
                user = User(full_name=payload.full_name, email=None if verify_email else email,
                            username=None if verify_email else payload.username, password_hash=hashed, role="farmer")
                db.add(user)
                db.flush()
                if verify_email:
                    link = AccountLink(user_id=user.id, email=email, pending=True, pending_username=payload.username)
                    db.add(link)
                    link.issued_at = utcnow()
                    db.flush()
            elif verify_email:
                link = db.get(AccountLink, user.id)
                if not verify_password(payload.password, user.password_hash) or link.pending_username != payload.username:
                    link.issued_at = None
                    user.password_hash = hashed
                user.full_name = payload.full_name
                link.pending_username = payload.username
            issued = issue(db, user, "verify") if verify_email else None
            db.commit()
            break
        except IntegrityError:
            db.rollback()
            if attempt:
                raise HTTPException(409, "Registration changed. Please retry.") from None
    if verify_email:
        send_code(email, issued)
        return {"verification_required": True, "message": "Check your email to verify your account before signing in."}
    return {"message": "Account created. Sign in to continue."}


# Illustrative monthly INR rates per acre, expressed in paise.
RATES = {"digital_twin": 10000, "automation": 25000}


@router.get("/pricing")
def pricing():
    return {"area_policy": AREA_POLICY, "rates": RATES, "currency": "INR", "period": "month", "provisional": True}


@router.post("/inquiries", status_code=201)
def inquire(payload: Inquiry, db: Session = Depends(get_db)):
    return save_quote(payload, db, payload.full_name, str(payload.email))


@router.post("/account/inquiries", status_code=201)
def account_inquiry(payload: Quote, actor: User = Depends(staff_or_farmer), db: Session = Depends(get_db)):
    return save_quote(payload, db, actor.full_name, actor.email, actor.id, actor.contact_phone or actor.phone)


def save_quote(payload, db, full_name, email, account_id=None, contact_phone=None):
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
    inquiry = PricingInquiry(**payload.model_dump(exclude={"email", "full_name"}), full_name=full_name, email=email,
                             account_id=account_id, contact_phone=contact_phone, rate_paise=rate, monthly_paise=monthly)
    db.add(inquiry)
    db.commit()
    return {"id": inquiry.id, "monthly_paise": monthly}


class PilotRequest(Contact):
    site: str = Field(min_length=1,max_length=120,pattern=r"^[^\x00]+$")
    goals: str = Field(min_length=1,max_length=1000,pattern=r"^[^\x00]+$")


@router.post("/terrasense/proposals", status_code=201)
def request_pilot(payload: PilotRequest, db: Session = Depends(get_db)):
    writable(db)
    if not controls(db).inquiries:
        raise HTTPException(503, "Proposal requests are temporarily paused.")
    inquiry = PricingInquiry(full_name=payload.full_name, email=str(payload.email), plan="terrasense_pilot",
                            acres_hundredths=0, rate_paise=0, message=f"Site: {payload.site}\n{payload.goals}")
    db.add(inquiry)
    db.commit()
    return {"id":inquiry.id}
