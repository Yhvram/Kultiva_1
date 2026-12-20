from datetime import datetime, timedelta, timezone
import base64
import hashlib
import json
import secrets
import jwt
import pyotp
from cryptography.fernet import Fernet
from pwdlib import PasswordHash
from app.config import settings

password_hash = PasswordHash.recommended()


def validate_password(password: str) -> None:
    if len(password) < 12 or len(password) > 128:
        raise ValueError("Password must contain between 12 and 128 characters.")
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise ValueError("Password must contain at least one letter and one number.")


def hash_password(password: str) -> str:
    validate_password(password)
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except Exception:
        return False


def create_access_token(subject: str, session_id: str | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": subject, "iat": now, "exp": now + timedelta(minutes=settings.access_token_expire_minutes)}
    if session_id:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def new_refresh_secret() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def mfa_fernet() -> Fernet:
    if settings.mfa_encryption_key:
        key = settings.mfa_encryption_key.encode("ascii")
    else:
        # Development convenience only; production startup requires a dedicated key.
        digest = hashlib.sha256(settings.jwt_secret_key.encode("utf-8")).digest()
        key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_mfa_secret(secret: str) -> str:
    return mfa_fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_mfa_secret(encrypted: str) -> str:
    return mfa_fernet().decrypt(encrypted.encode("ascii")).decode("utf-8")


def new_recovery_codes() -> tuple[list[str], str]:
    codes = [secrets.token_hex(5).upper() for _ in range(8)]
    hashes = [hashlib.sha256(code.encode("utf-8")).hexdigest() for code in codes]
    return codes, json.dumps(hashes)


def consume_recovery_code(code: str, stored: str | None) -> str | None:
    if not stored:
        return None
    hashes = json.loads(stored)
    candidate = hashlib.sha256(code.strip().upper().encode("utf-8")).hexdigest()
    if candidate not in hashes:
        return None
    hashes.remove(candidate)
    return json.dumps(hashes)


def verify_totp(encrypted_secret: str, code: str) -> bool:
    try:
        return pyotp.TOTP(decrypt_mfa_secret(encrypted_secret)).verify(code, valid_window=1)
    except Exception:
        return False
