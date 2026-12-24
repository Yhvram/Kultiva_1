from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    public_origin: str = "http://127.0.0.1:8010"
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
    app_name: str = "Kultiva API"
    brain_evaluation_file: Path | None = None
    brain_plan_dir: Path | None = None
    environment: str = "development"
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
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def secure_cookies(self) -> bool:
        return self.cookie_secure if self.cookie_secure is not None else self.environment.lower() == "production"


settings = Settings()

if settings.environment.lower() == "production":
    if len(settings.jwt_secret_key) < 32 or settings.jwt_secret_key == "development-only-change-this-secret":
        raise RuntimeError("Set a strong JWT_SECRET_KEY before starting in production.")
    if not settings.mfa_encryption_key:
        raise RuntimeError("Set MFA_ENCRYPTION_KEY before starting in production.")

if settings.smtp_host:
    from urllib.parse import urlsplit
    origin = urlsplit(settings.public_origin)
    local = settings.environment == "development" and origin.hostname in {"localhost", "127.0.0.1"}
    if (not settings.smtp_sender or not origin.hostname or origin.username or origin.password
            or origin.path not in ("", "/") or origin.query or origin.fragment
            or (origin.scheme != "https" and not (local and origin.scheme == "http"))):
        raise RuntimeError("Set SMTP_SENDER and a trusted HTTPS PUBLIC_ORIGIN for account links.")
