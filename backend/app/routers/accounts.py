"""Email ownership checks and password recovery for local credentials."""
import hashlib
import hmac
import logging
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Literal

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.audit import record_audit
from app.config import settings
from app.database import get_db
from app.models import AccountLink, AuthSession, User
from app.security import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Account emails"])
logger = logging.getLogger(__name__)
TTL = timedelta(minutes=20)
OTP_TTL = timedelta(minutes=10)
MAX_ATTEMPTS = 5


def otp_digest(uid, token):
    return hmac.new(settings.jwt_secret_key.encode(), f"email-otp:{uid}:{token}".encode(),
                    hashlib.sha256).hexdigest()


def deliver(address: str, purpose: str, token: str):
    if not settings.mail_enabled_for(address):
        return
    title = "Verify your email" if purpose == "otp" else "Reset your password"
    if purpose == "otp":
        body = f"Your Cultinex verification code is {token}. It expires in 10 minutes."
    else:
        body = f"Reset your password within 20 minutes.\n\n{settings.public_origin.rstrip('/')}/app/access.html#reset={token}"
    body += "\n\nIf you did not request this, ignore this email. Never share this message."
    if settings.resend_api_key:
        try:
            result = httpx.post("https://api.resend.com/emails", timeout=10,
                                headers={"Authorization": "Bearer " + settings.resend_api_key},
                                json={"from": settings.smtp_sender, "to": [address],
                                      "subject": "Cultinex · " + title, "text": body})
            result.raise_for_status()
        except httpx.HTTPError as exc:
            logger.error("Resend delivery failed (%s, status=%s)", type(exc).__name__,
                         getattr(getattr(exc, "response", None), "status_code", None))
            return False
        return
    message = EmailMessage()
    message["Subject"] = f"Cultinex · {title}"
    message["From"] = settings.smtp_sender
    message["To"] = address
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.error("Account email delivery failed. Check SMTP configuration.")
        return False


def pending_user(db, email):
    return db.scalar(select(User).join(AccountLink).where(
        AccountLink.email == email.lower(), AccountLink.pending.is_(True)
    ).with_for_update())


def issue(db, user, purpose, *, pending=False, resend=False):
    now = datetime.now(timezone.utc)
    link = db.get(AccountLink, user.id)
    if link is None:
        link = AccountLink(user_id=user.id, email=user.email, pending=pending)
        db.add(link)
    elif (not link.pending and link.email != user.email) or (purpose == "verify" and link.verified_at):
        return
    if link.digest and link.issued_at and link.issued_at.replace(tzinfo=timezone.utc) > now - timedelta(minutes=1):
        if purpose == "verify":
            if link.purpose == "otp-resend" or (link.purpose == "otp" and not resend):
                return
        elif link.purpose == purpose:
            return
    if purpose == "verify":
        purpose = "otp"
        token = f"{secrets.randbelow(1_000_000):06d}"
        if otp_digest(user.id, token) == link.digest:
            token = f"{(int(token) + 1 + secrets.randbelow(999_999)) % 1_000_000:06d}"
        link.digest = otp_digest(user.id, token)
        link.otp_attempts = 0
    else:
        token = secrets.token_urlsafe(32)
        link.digest = hashlib.sha256(token.encode()).hexdigest()
    link.purpose = "otp-resend" if resend else purpose
    link.issued_at = now
    return purpose, token


def send_code(address, issued):
    if issued and deliver(address, *issued) is False:
        raise HTTPException(503, "Email delivery failed. Wait one minute and request another code.")


class RequestLink(BaseModel):
    email: EmailStr
    purpose: Literal["verify", "reset"]


class CompleteLink(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    purpose: Literal["verify", "reset"]
    password: str = Field(min_length=1, max_length=128)


@router.post("/request-link", status_code=202)
def request_link(payload: RequestLink, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not settings.mail_enabled_for(payload.email):
        raise HTTPException(503, "Email delivery is unavailable. Contact your administrator.")
    user = db.scalar(select(User).where(User.email == payload.email.lower()).with_for_update())
    if payload.purpose == "verify":
        user = pending_user(db, payload.email)
    if user and user.is_active and user.has_password:
        issued = issue(db, user, payload.purpose)
        db.commit()
        if issued:
            tasks.add_task(deliver, payload.email.lower(), *issued)
    return {"message": "If eligible, you will receive an email. Check your inbox and spam folder."}


class ResendCode(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


@router.post("/resend-code")
def resend_code(payload: ResendCode, db: Session = Depends(get_db)):
    user = pending_user(db, payload.email)
    link = db.get(AccountLink, user.id) if user else None
    if not (link and link.pending and user.is_active and user.has_password
            and verify_password(payload.password, user.password_hash)):
        raise HTTPException(400, "Check your email and signup password.")
    if not settings.mail_enabled_for(payload.email):
        raise HTTPException(503, "Email delivery is unavailable.")
    issued = issue(db, user, "verify", resend=True)
    if not issued:
        raise HTTPException(429, "Wait one minute before requesting a new code.")
    db.commit()
    send_code(payload.email.lower(), issued)
    return {"message": "Check your inbox and spam folder for the new code."}


class VerifyEmail(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^[0-9]{6}$")
    password: str = Field(min_length=1, max_length=128)


@router.post("/verify-email")
def verify_email(payload: VerifyEmail, db: Session = Depends(get_db)):
    invalid = HTTPException(400, "Check your code and password or request a new code.")
    user = pending_user(db, payload.email)
    if not user or not user.is_active or not user.has_password:
        raise invalid
    link = db.get(AccountLink, user.id)
    now = datetime.now(timezone.utc)
    if (not link or not link.pending or link.verified_at or link.email != payload.email.lower() or link.purpose not in {"otp", "otp-resend"} or not link.digest
            or link.otp_attempts >= MAX_ATTEMPTS or not link.issued_at
            or link.issued_at.replace(tzinfo=timezone.utc) + OTP_TTL <= now):
        raise invalid
    claim = update(AccountLink).where(AccountLink.user_id == user.id,
                                      AccountLink.digest == link.digest,
                                      AccountLink.otp_attempts < MAX_ATTEMPTS)
    if (not hmac.compare_digest(otp_digest(user.id, payload.code), link.digest)
            or not verify_password(payload.password, user.password_hash)):
        db.execute(claim.values(otp_attempts=AccountLink.otp_attempts + 1))
        db.commit()
        raise invalid
    if db.execute(claim.values(digest=None, purpose=None, verified_at=now,
                               pending=False, otp_attempts=0)).rowcount != 1:
        raise invalid
    user.email = link.email
    user.username = link.pending_username or user.username
    link.pending_username = None
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email or username already confirmed. Edit your signup details or sign in.") from None
    record_audit(db, user, "auth.email.verify", "user", user.id)
    db.commit()
    return {"verified": True, "message": "Email verified. Sign in to continue."}


@router.post("/complete-link")
def complete_link(payload: CompleteLink, db: Session = Depends(get_db)):
    digest = hashlib.sha256(payload.token.encode()).hexdigest()
    now = datetime.now(timezone.utc)
    invalid = HTTPException(400, "Invalid or expired link. Request a new email.")
    uid = db.scalar(select(AccountLink.user_id).where(AccountLink.digest == digest))
    if not uid:
        raise invalid
    user = db.scalar(select(User).where(User.id == uid).with_for_update())
    link = db.get(AccountLink, uid)
    if (not user or not user.is_active or not user.has_password or not link or link.email != user.email
            or (link.pending and payload.purpose == "reset") or link.purpose != payload.purpose or link.digest != digest
            or link.issued_at.replace(tzinfo=timezone.utc) + TTL <= now):
        raise invalid
    if payload.purpose == "reset" and verify_password(payload.password, user.password_hash):
        raise HTTPException(400, "New password must differ from the current password")
    # Claim once, including on databases without SELECT FOR UPDATE.
    claimed = db.execute(update(AccountLink).where(
        AccountLink.user_id == uid, AccountLink.digest == digest
    ).values(digest=None, purpose=None))
    if claimed.rowcount != 1:
        raise invalid
    if payload.purpose == "verify":
        if not verify_password(payload.password, user.password_hash):
            db.commit()
            raise invalid
    else:
        try:
            user.password_hash = hash_password(payload.password)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        user.failed_login_attempts = 0
        user.locked_until = None
        db.execute(update(AuthSession).where(AuthSession.user_id == uid,
                   AuthSession.revoked_at.is_(None)).values(revoked_at=now))
    link.verified_at = now
    link.pending = False
    record_audit(db, user, "auth.email." + payload.purpose, "user", uid)
    db.commit()
    return {"message": "Email verified. Sign in to continue." if payload.purpose == "verify"
            else "Password changed. Sign in again."}
