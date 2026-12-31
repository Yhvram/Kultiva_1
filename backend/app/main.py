from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from app.limits import WriteLimiter
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import AccountLink, User, PlatformControls
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import accounts, admin, auth, brain, external, farms, public, developer, workspace, parcels, reports

from contextlib import asynccontextmanager
from app.database import SessionLocal


@asynccontextmanager
async def lifespan(app):
    if settings.database_url.startswith("postgresql"):
        # Only pre-migration developer rows receive the sentinel. Never regrant on restart.
        with SessionLocal.begin() as db:
            for user in db.scalars(select(User).where(User.developer_grants == -1).with_for_update()):
                grants = settings.developer_access.get((user.email or "").lower())
                user.developer_grants = (None if grants is None or user.role != "developer" else
                                         int("farms" in grants) + 2 * int("inquiries" in grants))
    yield


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
)

writes = WriteLimiter()


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Keep field locations for form hints without echoing submitted credentials.
    details = [{"loc": e["loc"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse({"detail": details}, status_code=422)


@app.middleware("http")
async def security_headers(request, call_next):
    source = request.client.host if request.client else "unknown"
    if (request.method == "POST" and settings.environment.lower() == "production"
            and not writes.allow(request.url.path, source)):
        response = JSONResponse({"detail": "Too many requests. Try again in one minute."},
                                status_code=429, headers={"Retry-After": "60"})
    else:
        response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.environment.lower() == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path.startswith(("/api/", "/health")):
        response.headers["Cache-Control"] = "no-store"
    return response

app.include_router(reports.router, prefix="/api/v1")
app.include_router(parcels.router, prefix="/api/v1")
app.include_router(developer.router, prefix="/api/v1")
app.include_router(workspace.router, prefix="/api/v1")
app.include_router(accounts.router, prefix="/api/v1")
app.include_router(external.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(farms.router, prefix="/api/v1")
app.include_router(public.router, prefix="/api/v1")
app.include_router(brain.router, prefix="/api/v1")

@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": "terratwin-api"}


@app.get("/health/build", tags=["health"])
def build():
    return {"version": app.version, "commit": settings.render_git_commit or "local",
            "environment": "staging" if settings.staging_mode else settings.environment}


@app.get("/health/ready", tags=["health"])
def readiness(db: Session = Depends(get_db)):
    """Check database connectivity and the account schema without reading records."""
    try:
        if db.execute(select(PlatformControls).where(PlatformControls.id == 1)).scalar_one_or_none() is None:
            raise HTTPException(503, "Platform configuration unavailable")
        db.execute(select(User.subscription_plan, User.username, User.external_id, AccountLink.pending, AccountLink.otp_attempts).outerjoin(
            AccountLink, AccountLink.user_id == User.id
        ).limit(0))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database unavailable") from None
    return {"status": "ready"}
