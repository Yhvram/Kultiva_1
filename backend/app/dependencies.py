from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
import jwt
from app.database import get_db
from app.models import AuthSession, User
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication session",
        headers={"WWW-Authenticate": "Bearer"},
    )
    cookie_auth = False
    if not token:
        token = request.cookies.get("tt_access")
        cookie_auth = bool(token)
    if not token:
        raise unauthorized

    # Cookie-authenticated state-changing requests must carry the matching CSRF token.
    if cookie_auth and request.method not in {"GET", "HEAD", "OPTIONS"}:
        csrf_cookie = request.cookies.get("tt_csrf")
        csrf_header = request.headers.get("x-csrf-token")
        if not csrf_cookie or not csrf_header or not secrets_compare(csrf_cookie, csrf_header):
            raise HTTPException(status_code=403, detail="CSRF validation failed")

    try:
        payload = decode_access_token(token)
        user_id = int(payload.get("sub", ""))
    except (jwt.PyJWTError, TypeError, ValueError):
        raise unauthorized

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized

    if user.role not in {"admin", "farmer", "developer"}:
        raise unauthorized
    session_id = payload.get("sid")
    if user.role == "developer" and (not session_id or not developer_allowed(user)):
        raise unauthorized
    if session_id:
        session = db.get(AuthSession, session_id)
        now = datetime.now(timezone.utc)
        if session is None or session.user_id != user.id or session.revoked_at is not None:
            raise unauthorized
        expiry = session.expires_at
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if user.role == "developer" and user.mfa_enabled and not session.developer_mfa:
            raise unauthorized
        if expiry <= now:
            raise unauthorized
    return user


def secrets_compare(left: str, right: str) -> bool:
    import hmac
    return hmac.compare_digest(left, right)


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role == "developer":
        return require_developer(user)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator permission required")
    if not user.mfa_enabled:
        raise HTTPException(status_code=403, detail="Administrator MFA enrollment is required")
    return user


def developer_allowed(user: User) -> bool:
    return (user.role == "developer" and (user.has_password or user.google_linked)
            and bool(user.email) and user.developer_grants in range(4))


def require_developer(user: User = Depends(get_current_user)) -> User:
    if not developer_allowed(user) or not user.mfa_enabled:
        raise HTTPException(403, "Developer authorization and MFA required.")
    return user


def staff_or_farmer(user: User = Depends(get_current_user)) -> User:
    if user.role == "developer":
        return require_developer(user)
    if user.role == "admin":
        return require_admin(user)
    return user


def grant(user: User, permission: str):
    require_developer(user)
    if permission not in user.granted_permissions:
        raise HTTPException(403, "Additional developer permission required.")
