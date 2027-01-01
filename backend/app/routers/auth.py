from datetime import datetime, timedelta, timezone
import secrets
import uuid
import pyotp
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user, developer_allowed
from app.models import AccountLink, AuthSession, User
from app.audit import record_audit
from app.security import (
    create_access_token, encrypt_mfa_secret, hash_password,
    hash_refresh_secret, new_recovery_codes, new_refresh_secret, verify_password, verify_totp, consume_recovery_code,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    contact_phone: str | None = Field(None, pattern=r"^\+[1-9][0-9]{7,14}$")
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    otp: str | None = Field(default=None, min_length=6, max_length=16)


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict
    mfa_setup_required: bool = False


def _set_auth_cookies(response: Response, access_token: str, refresh_value: str, csrf: str) -> None:
    common = {
        "secure": settings.secure_cookies,
        "samesite": settings.cookie_samesite,
        "domain": settings.cookie_domain,
    }
    response.set_cookie("tt_access", access_token, httponly=True, max_age=settings.access_token_expire_minutes * 60, path="/", **common)
    response.set_cookie("tt_refresh", refresh_value, httponly=True, max_age=settings.refresh_token_expire_days * 86400, path="/api/v1/auth", **common)
    response.set_cookie("tt_csrf", csrf, httponly=False, max_age=settings.refresh_token_expire_days * 86400, path="/", **common)


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("tt_access", path="/", secure=settings.secure_cookies, samesite=settings.cookie_samesite, domain=settings.cookie_domain)
    response.delete_cookie("tt_refresh", path="/api/v1/auth", secure=settings.secure_cookies, samesite=settings.cookie_samesite, domain=settings.cookie_domain)
    response.delete_cookie("tt_csrf", path="/", secure=settings.secure_cookies, samesite=settings.cookie_samesite, domain=settings.cookie_domain)


def _issue_session(db: Session, user: User, *, mfa_verified: bool) -> tuple[str, str, str]:
    session_id = str(uuid.uuid4())
    refresh_secret = new_refresh_secret()
    refresh_value = f"{session_id}.{refresh_secret}"
    now = datetime.now(timezone.utc)
    session = AuthSession(
        id=session_id,
        developer_mfa=user.role == "developer" and mfa_verified,
        user_id=user.id,
        refresh_token_hash=hash_refresh_secret(refresh_secret),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        last_used_at=now,
    )
    db.add(session)
    access_token = create_access_token(str(user.id), session_id)
    return access_token, refresh_value, session_id


def _check_csrf(request: Request) -> None:
    import hmac
    cookie = request.cookies.get("tt_csrf")
    header = request.headers.get("x-csrf-token")
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if user is None:
        from app.routers.accounts import pending_user
        user = pending_user(db, email)
    check_password_login(db, user, payload.password)
    if user.role == "developer" and not developer_allowed(user):
        raise HTTPException(403, "Developer access is disabled.")

    check_staff_mfa(db, user, payload.otp)
    if payload.contact_phone:
        user.contact_phone = payload.contact_phone
    return finish_login(db, user, response, mfa_verified=user.mfa_enabled)


def check_staff_mfa(db, user, otp):
    if user.role in {"admin", "developer"} and user.mfa_enabled:
        accepted = bool(otp and user.mfa_secret_encrypted and verify_totp(user.mfa_secret_encrypted, otp))
        if not accepted and otp and user.mfa_recovery_codes:
            remaining = consume_recovery_code(otp, user.mfa_recovery_codes)
            if remaining is not None:
                user.mfa_recovery_codes = remaining
                accepted = True
        if not accepted:
            if otp:
                failed_login(db, user)
            raise HTTPException(status_code=401, detail="A valid staff MFA code is required")


def failed_login(db: Session, user: User):
    now = datetime.now(timezone.utc)
    user.failed_login_attempts += 1
    if user.failed_login_attempts >= settings.login_max_attempts:
        user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
        user.failed_login_attempts = 0
    record_audit(db, user, "auth.login.failed", "user", user.id, "Invalid credentials")
    db.commit()


def check_lock(user):
    now = datetime.now(timezone.utc)
    if user:
        locked = user.locked_until
        if locked and locked.tzinfo is None:
            locked = locked.replace(tzinfo=timezone.utc)
        if locked and locked > now:
            raise HTTPException(status_code=429, detail="Too many failed login attempts. Try again later.")


def check_password_login(db: Session, user: User | None, password: str):
    check_lock(user)
    valid = user is not None and user.is_active and verify_password(password, user.password_hash)
    if not valid:
        if user:
            failed_login(db, user)
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    link = db.get(AccountLink, user.id)
    if link and link.pending:
        raise HTTPException(403, "Verify your email before signing in. You can request another code.")


def finish_login(db: Session, user: User, response: Response, *, mfa_verified=False):
    if user.role == "developer" and (not developer_allowed(user) or (user.mfa_enabled and not mfa_verified)):
        raise HTTPException(403, "Developer authorization and MFA required.")
    user.failed_login_attempts = 0
    user.locked_until = None
    access, refresh, session_id = _issue_session(db, user, mfa_verified=mfa_verified)
    record_audit(db, user, "auth.login.succeeded", "auth_session", session_id)
    db.commit()
    _set_auth_cookies(response, access, refresh, secrets.token_urlsafe(32))
    return LoginResponse(
        access_token=access,
        user={"id": user.id, "email": user.email, "full_name": user.full_name, "username": user.username, "role": user.role},
        mfa_setup_required=(user.role in {"admin", "developer"} and not user.mfa_enabled),
    )


@router.post("/refresh", response_model=LoginResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    _check_csrf(request)
    raw = request.cookies.get("tt_refresh")
    if not raw or "." not in raw:
        raise HTTPException(status_code=401, detail="Refresh session missing")
    session_id, secret = raw.split(".", 1)
    session = db.get(AuthSession, session_id, with_for_update=True)
    now = datetime.now(timezone.utc)
    if session is None:
        raise HTTPException(status_code=401, detail="Refresh session invalid")
    expiry = session.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if session.revoked_at is not None or expiry <= now:
        raise HTTPException(status_code=401, detail="Refresh session expired or revoked")
    if not secrets.compare_digest(session.refresh_token_hash, hash_refresh_secret(secret)):
        # Reuse or tampering: revoke the entire session family represented by this session.
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Refresh token reuse detected; session revoked")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        session.revoked_at = now
        db.commit()
        raise HTTPException(status_code=401, detail="Account unavailable")

    if user.role == "developer" and (not developer_allowed(user) or not session.developer_mfa):
        raise HTTPException(403, "Sign in again with MFA.")
    new_secret = new_refresh_secret()
    new_hash = hash_refresh_secret(new_secret)
    session.replaced_by_hash = new_hash
    session.refresh_token_hash = new_hash
    session.last_used_at = now
    access = create_access_token(str(user.id), session.id)
    refresh_value = f"{session.id}.{new_secret}"
    _set_auth_cookies(response, access, refresh_value, secrets.token_urlsafe(32))
    db.commit()
    return LoginResponse(access_token=access, user={"id": user.id, "email": user.email, "full_name": user.full_name, "username": user.username, "role": user.role}, mfa_setup_required=(user.role in {"admin", "developer"} and not user.mfa_enabled))


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    _check_csrf(request)
    raw = request.cookies.get("tt_refresh")
    if raw and "." in raw:
        session_id = raw.split(".", 1)[0]
        session = db.get(AuthSession, session_id, with_for_update=True)
        if session and session.revoked_at is None:
            session.revoked_at = datetime.now(timezone.utc)
            record_audit(db, db.get(User, session.user_id), "auth.logout", "auth_session", session_id)
            db.commit()
    _clear_auth_cookies(response)
    return {"message": "Logged out"}


@router.get("/me")
def read_me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name, "username": user.username, "role": user.role, "mfa_enabled": user.mfa_enabled, "contact_phone": user.contact_phone, "external": bool(user.external_id), "has_password": user.has_password, "plan": user.subscription_plan}


@router.post("/mfa/setup")
def mfa_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role not in {"admin", "developer"}:
        raise HTTPException(status_code=403, detail="MFA enrollment is reserved for staff")
    db.refresh(user, with_for_update=True)
    if user.mfa_enabled:
        raise HTTPException(status_code=409, detail="MFA is already enabled")
    secret = pyotp.random_base32()
    user.mfa_secret_encrypted = encrypt_mfa_secret(secret)
    user.mfa_enabled = False
    user.mfa_recovery_codes = None
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="Cultinex")
    return {"secret": secret, "otpauth_uri": uri, "message": "Add this account to an authenticator app, then verify a code to enable MFA."}


@router.post("/mfa/enable")
def mfa_enable(payload: MfaCodeRequest, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.refresh(user, with_for_update=True)
    if user.mfa_enabled:
        raise HTTPException(status_code=409, detail="MFA is already enabled")
    if user.role not in {"admin", "developer"} or not user.mfa_secret_encrypted:
        raise HTTPException(status_code=400, detail="Start administrator MFA enrollment first")
    if not verify_totp(user.mfa_secret_encrypted, payload.code):
        raise HTTPException(status_code=400, detail="Invalid authenticator code")
    codes, stored = new_recovery_codes()
    user.mfa_enabled = True
    user.mfa_recovery_codes = stored
    # Password-only sessions must never inherit administrator privileges.
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)).update(
        {"revoked_at": datetime.now(timezone.utc)}
    )
    record_audit(db, user, "auth.mfa.enabled", "user", user.id)
    db.commit()
    _clear_auth_cookies(response)
    return {"message": "Administrator MFA enabled", "recovery_codes": codes, "warning": "Store these recovery codes securely. They are shown only once."}


@router.post("/password/change")
def change_password(payload: PasswordChangeRequest, response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    try:
        new_hash = hash_password(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if verify_password(payload.new_password, user.password_hash):
        raise HTTPException(status_code=400, detail="New password must differ from the current password")
    user.password_hash = new_hash
    link = db.get(AccountLink, user.id)
    if link:
        link.digest = link.purpose = None
    now = datetime.now(timezone.utc)
    db.query(AuthSession).filter(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None)).update({"revoked_at": now})
    record_audit(db, user, "auth.password.changed", "user", user.id)
    db.commit()
    _clear_auth_cookies(response)
    return {"message": "Password changed. All existing sessions have been revoked; sign in again."}
