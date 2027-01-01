from datetime import datetime, timezone
from sqlalchemy import text as sql_text, event, JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, Text, Index, func, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(30))
    __table_args__ = (Index("ux_users_username", func.lower(username), unique=True),)
    contact_phone: Mapped[str | None] = mapped_column(String(16))
    subscription_plan: Mapped[str | None] = mapped_column(String(24))
    phone: Mapped[str | None] = mapped_column(String(16), unique=True)
    external_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="farmer")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Phase 3A authentication controls
    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfa_recovery_codes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # NULL disables developer access. Bits grant farms (1) and inquiries (2).
    developer_grants: Mapped[int | None] = mapped_column(Integer)

    @property
    def granted_permissions(self):
        return {name for name, bit in (("farms", 1), ("inquiries", 2))
                if self.developer_grants in range(4) and self.developer_grants & bit}

    @property
    def google_linked(self) -> bool:
        return bool(self.email and self.external_id and self.external_id.split(":", 2)[1:2] == ["google.com"])

    @property
    def has_password(self) -> bool:
        return self.password_hash != "!"

    memberships: Mapped[list["FarmMembership"]] = relationship(back_populates="user")
    sessions: Mapped[list["AuthSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Farm(Base):
    __tablename__ = "farms"
    monitor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    parcel: Mapped[dict | None] = mapped_column(JSON)
    submission_key: Mapped[str | None] = mapped_column(String(64), unique=True)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    crop: Mapped[str | None] = mapped_column(String(100))
    location: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    memberships: Mapped[list["FarmMembership"]] = relationship(back_populates="farm")


class FarmMembership(Base):
    __tablename__ = "farm_memberships"
    __table_args__ = (UniqueConstraint("user_id", "farm_id", name="uq_user_farm_membership"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    farm_id: Mapped[int] = mapped_column(ForeignKey("farms.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped[User] = relationship(back_populates="memberships")
    farm: Mapped[Farm] = relationship(back_populates="memberships")


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (Index("ix_auth_sessions_user_id", "user_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    developer_mfa: Mapped[bool] = mapped_column(Boolean, server_default=false())
    refresh_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    target_type: Mapped[str] = mapped_column(String(80), nullable=False)
    target_id: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PricingInquiry(Base):
    account_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    contact_phone: Mapped[str | None] = mapped_column(String(16))
    __tablename__ = "pricing_inquiries"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str | None] = mapped_column(String(255))
    area: Mapped[str | None] = mapped_column(String(32))
    area_unit: Mapped[str | None] = mapped_column(String(8))
    monthly_paise: Mapped[int | None] = mapped_column(BigInteger)
    acres_hundredths: Mapped[int] = mapped_column(Integer)
    plan: Mapped[str] = mapped_column(String(24))
    rate_paise: Mapped[int] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AccountLink(Base):
    pending_username: Mapped[str | None] = mapped_column(String(30))
    """One outstanding account action per user, plus email confirmation state."""
    __tablename__ = "account_links"
    __table_args__ = (Index("uq_pending_signup_email", "email", unique=True,
                            postgresql_where=sql_text("pending"), sqlite_where=sql_text("pending")),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    email: Mapped[str] = mapped_column(String(255))
    otp_attempts: Mapped[int] = mapped_column(Integer, server_default="0", nullable=False)
    pending: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purpose: Mapped[str | None] = mapped_column(String(10))
    digest: Mapped[str | None] = mapped_column(String(64), unique=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PlatformControls(Base):
    __tablename__ = "platform_controls"

    id: Mapped[int] = mapped_column(primary_key=True)
    maintenance: Mapped[bool] = mapped_column(Boolean, server_default=false())
    registration: Mapped[bool] = mapped_column(Boolean, server_default=true())
    recommendations: Mapped[bool] = mapped_column(Boolean, server_default=true())
    inquiries: Mapped[bool] = mapped_column(Boolean, server_default=true())
    model_version: Mapped[str | None] = mapped_column(String(128))
    revision: Mapped[int] = mapped_column(Integer, server_default="1")


# Match the Alembic seed when creating isolated databases with metadata.create_all.
@event.listens_for(PlatformControls.__table__, "after_create")
def seed_controls(table, connection, **kwargs):
    connection.execute(table.insert().values(id=1))
