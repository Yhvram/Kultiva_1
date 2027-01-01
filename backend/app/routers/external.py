"""Exchange fresh Firebase credentials for local farmer sessions."""
import re
import time
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, EmailStr, Field, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import settings
from app.controls import registration_open
from app.database import get_db
from app.models import User
from app.routers.auth import check_lock, check_staff_mfa, check_password_login, finish_login, LoginResponse

router = APIRouter(prefix="/auth", tags=["authentication"])
keys = jwt.PyJWKClient(
    "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com",
    timeout=5,
)


class Exchange(BaseModel):
    otp: str | None = Field(None, max_length=64)
    token: str = Field(min_length=1, max_length=8192)
    provider: Literal["google.com", "phone"]
    action: Literal["signup", "login", "link"]
    password: str | None = Field(default=None, min_length=1, max_length=128)
    full_name: str = Field(default="", max_length=160)


@router.get("/providers")
def providers():
    project = settings.firebase_project_id
    if not (project and settings.firebase_api_key and settings.firebase_app_id):
        return {"google.com": False, "phone": False}
    return {
        "google.com": settings.firebase_google_enabled,
        "phone": settings.firebase_phone_enabled,
        "config": dict(projectId=project, apiKey=settings.firebase_api_key,
                       appId=settings.firebase_app_id, authDomain=f"{project}.firebaseapp.com"),
    }


def verify(payload: Exchange):
    project = settings.firebase_project_id
    try:
        key = keys.get_signing_key_from_jwt(payload.token)
        claims = jwt.decode(
            payload.token, key.key, algorithms=["RS256"], audience=project,
            issuer=f"https://securetoken.google.com/{project}",
            options={"require": ["exp", "iat", "sub", "auth_time"], "strict_aud": True},
        )
        now = time.time()
        firebase = claims["firebase"]
        if (not isinstance(firebase, dict) or firebase.get("tenant")
                or firebase.get("sign_in_provider") != payload.provider
                or not 0 < len(claims["sub"]) <= 128
                or not 0 <= now - claims["auth_time"] <= 300):
            raise ValueError
        if payload.provider == "phone":
            phone = claims["phone_number"]
            if not re.fullmatch(r"\+[1-9][0-9]{7,14}", phone):
                raise ValueError
            return claims["sub"], None, phone, None
        email = TypeAdapter(EmailStr).validate_python(claims["email"]).lower()
        if claims.get("email_verified") is not True or len(email) > 255:
            raise ValueError
        name = claims.get("name")
        if not isinstance(name, str) or len(name.strip()) < 2 or "\x00" in name:
            name = email.split("@")[0]
        return claims["sub"], email, None, name.strip()[:160]
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Verification unavailable. Try again later.") from None
    except (jwt.PyJWTError, ValidationError, KeyError, TypeError, ValueError):
        raise HTTPException(401, "Please verify your identity again.") from None


@router.post("/external", response_model=LoginResponse)
def exchange(payload: Exchange, response: Response, db: Session = Depends(get_db)):
    if not providers()[payload.provider]:
        raise HTTPException(503, "This sign-in method is unavailable.")
    subject, email, phone, google_name = verify(payload)
    identity = f"{settings.firebase_project_id}:{payload.provider}:{subject}"
    user = db.scalar(select(User).where(User.external_id == identity).with_for_update())
    if user:
        if (not user.is_active or user.email != email or user.phone != phone
                or (user.role != "farmer" and payload.provider != "google.com")):
            raise HTTPException(403, "Use your original sign-in method or contact your administrator.")
        if user.role in {"admin", "developer"}:
            check_lock(user)
            check_staff_mfa(db, user, payload.otp)
            return finish_login(db,user,response,mfa_verified=user.mfa_enabled)
        if user.role != "farmer" or user.mfa_enabled:
            raise HTTPException(403, "Account unavailable.")
        return finish_login(db, user, response)

    if email:
        existing = db.scalar(select(User).where(User.email == email).with_for_update())
        if existing:
            if (existing.external_id or not existing.has_password or not existing.is_active
                    or existing.role != "farmer" or existing.mfa_enabled or existing.phone):
                raise HTTPException(403, "Use your original sign-in method or contact your administrator.")
            if payload.action != "link" or not payload.password:
                raise HTTPException(409, "Confirm your Cultinex password to link Google.")
            check_password_login(db, existing, payload.password)
            existing.external_id = identity
            record_audit(db, existing, "auth.google.linked", "user", existing.id)
            return finish_login(db, existing, response)
    if payload.action == "link":
        raise HTTPException(400, "Please verify your identity again.")
    if not email and payload.action == "login":
        raise HTTPException(401, "Sign up first or use your original sign-in method.")
    registration_open(db)
    name = google_name or payload.full_name.strip()
    if email and len(name) < 2:
        name = "Farmer"
    if len(name) < 2 or "\x00" in name:
        raise HTTPException(422, "Enter your full name.")
    user = User(email=email, phone=phone, external_id=identity, full_name=name,
                password_hash="!", role="farmer")
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Use your original sign-in method.") from None
    return finish_login(db, user, response)
