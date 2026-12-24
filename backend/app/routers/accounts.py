"""Email ownership checks and password recovery for local credentials."""
import hashlib
import logging
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import settings
from app.database import get_db
from app.models import AccountLink, AuthSession, User
from app.security import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Account emails"])
logger = logging.getLogger(__name__)
TTL = timedelta(minutes=20)


def deliver(address: str, purpose: str, token: str):
    title = "Verify your email" if purpose == "verify" else "Reset your password"
    url = f"{settings.public_origin.rstrip('/')}/app/access.html#{purpose}={token}"
    message = EmailMessage()
    message["Subject"] = f"Kultiva · {title}"
    message["From"] = settings.smtp_sender
    message["To"] = address
    message.set_content(f"{title} within 20 minutes.\n\n{url}\n\n"
                        "If you did not request this, ignore this email. Never share the link.")
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.error("Account email delivery failed. Check SMTP configuration.")


def issue(db, user, purpose, tasks, *, pending=False):
    now = datetime.now(timezone.utc)
    link = db.get(AccountLink, user.id)
    if link is None:
        link = AccountLink(user_id=user.id, email=user.email, pending=pending)
        db.add(link)
    elif link.email != user.email or (purpose == "verify" and link.verified_at):
        return
    elif link.digest and link.issued_at.replace(tzinfo=timezone.utc) > now - timedelta(minutes=1):
        return
    token = secrets.token_urlsafe(32)
    link.digest = hashlib.sha256(token.encode()).hexdigest()
    link.purpose = purpose
    link.issued_at = now
    tasks.add_task(deliver, user.email, purpose, token)


class RequestLink(BaseModel):
    email: EmailStr
    purpose: Literal["verify", "reset"]


class CompleteLink(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    purpose: Literal["verify", "reset"]
    password: str = Field(min_length=1, max_length=128)


@router.post("/request-link", status_code=202)
def request_link(payload: RequestLink, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not settings.smtp_host:
        raise HTTPException(503, "Email delivery is unavailable. Contact your administrator.")
    user = db.scalar(select(User).where(User.email == payload.email.lower()).with_for_update())
    if user and user.is_active and not user.external_id:
        issue(db, user, payload.purpose, tasks)
        db.commit()
    return {"message": "If eligible, you will receive an email. Check your inbox and spam folder."}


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
    if (not user or not user.is_active or user.external_id or not link or link.email != user.email
            or link.purpose != payload.purpose or link.digest != digest
            or link.issued_at.replace(tzinfo=timezone.utc) + TTL <= now):
        raise invalid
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
