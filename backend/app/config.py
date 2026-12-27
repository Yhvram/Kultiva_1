from pathlib import Path
from typing import Literal
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    public_origin: str = "http://127.0.0.1:8010"
    resend_api_key: str = ""
    mail_test_recipient: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_sender: str = ""
    smtp_username: str = ""
    smtp_password: str = ""
    firebase_project_id: str = ""
    firebase_api_key: str = ""
    firebase_app_id: str = ""
    firebase_google_enabled: bool = False
    firebase_phone_enabled: bool = False
    app_name: str = "Cultinex API"
    brain_evaluation_file: Path | None = None
    brain_plan_dir: Path | None = None
    environment: str = "development"
    staging_mode: bool = False
    developer_access: dict[str, set[Literal["farms", "inquiries"]]] = Field(default_factory=dict)
    render_git_commit: str = ""

    database_url: str = "sqlite:///./terratwin_dev.db"
    jwt_secret_key: str = "development-only-change-this-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10
    refresh_token_expire_days: int = 14
    cors_origins: str = "http://127.0.0.1:8010,http://localhost:8010"
    cookie_secure: bool | None = None
    cookie_samesite: str = "lax"
    cookie_domain: str | None = None
    mfa_encryption_key: str | None = None
    login_max_attempts: int = 5
    login_lock_minutes: int = 15

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def app_version(self) -> str:
        return (Path(__file__).resolve().parents[2] / "VERSION").read_text().strip()

    def check_release_mail(self):
        if self.environment.lower() != "production" or self.staging_mode:
            return
        if (not self.mail_enabled or self.mail_test_recipient.strip()
                or "@resend.dev" in self.smtp_sender.lower()):
            raise RuntimeError("Production needs email delivery for all customers from a verified domain.")

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, value: str) -> str:
        # Preserve URL escaping and TLS parameters from the provider.
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @property
    def mail_enabled(self) -> bool:
        return bool(self.smtp_host or self.resend_api_key)

    def mail_enabled_for(self, address: str) -> bool:
        recipient = self.mail_test_recipient.strip().lower()
        return self.mail_enabled and (not recipient or address.lower() == recipient)

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def secure_cookies(self) -> bool:
        return self.cookie_secure if self.cookie_secure is not None else self.environment.lower() == "production"


settings = Settings()
settings.check_release_mail()

if settings.environment.lower() == "production":
    from cryptography.fernet import Fernet
    from sqlalchemy.engine import make_url

    target = make_url(settings.database_url)
    if target.drivername != "postgresql+psycopg" or not target.host:
        raise RuntimeError("Production requires a PostgreSQL DATABASE_URL.")
    if target.query.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        raise RuntimeError("Production DATABASE_URL must include sslmode=require or stronger.")
    if not settings.secure_cookies:
        raise RuntimeError("Secure cookies are required in production.")
    if settings.jwt_secret_key.startswith("replace-"):
        raise RuntimeError("Replace the JWT secret placeholder.")
    if len(settings.jwt_secret_key) < 32 or settings.jwt_secret_key == "development-only-change-this-secret":
        raise RuntimeError("Set a strong JWT_SECRET_KEY before starting in production.")
    if not settings.mfa_encryption_key:
        raise RuntimeError("Set MFA_ENCRYPTION_KEY before starting in production.")
    Fernet(settings.mfa_encryption_key)

if settings.mail_enabled:
    from urllib.parse import urlsplit
    if settings.resend_api_key and "@resend.dev" in settings.smtp_sender.lower() and not settings.mail_test_recipient.strip():
        raise RuntimeError("Set MAIL_TEST_RECIPIENT for the Resend test sender.")
    origin = urlsplit(settings.public_origin)
    local = settings.environment == "development" and origin.hostname in {"localhost", "127.0.0.1"}
    if (not settings.smtp_sender or not origin.hostname or origin.username or origin.password
            or origin.path not in ("", "/") or origin.query or origin.fragment
            or (origin.scheme != "https" and not (local and origin.scheme == "http"))):
        raise RuntimeError("Set SMTP_SENDER and a trusted HTTPS PUBLIC_ORIGIN for account links.")
