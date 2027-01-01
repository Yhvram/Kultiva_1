"""Optional same-origin entry point for a checkout containing the website."""
from pathlib import Path

from fastapi import Depends, HTTPException
from app.dependencies import require_admin, require_developer
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.main import app

ROOT = Path(__file__).resolve().parents[2]
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/app/admin.html", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_console():
    return FileResponse(ROOT / "app" / "admin.html", headers={"Cache-Control": "no-store"})


@app.get("/app/{page}", include_in_schema=False)
def dashboard(page: str):
    if page not in {"profile.html", "change-password.html", "terrasense.html", "about.html", "access.html", "signup.html", "workspace.html", "farmer.html"}:
        raise HTTPException(404)
    return FileResponse(ROOT / "app" / page, headers={"Cache-Control": "no-store"})


@app.get("/developer", include_in_schema=False, dependencies=[Depends(require_developer)])
def developer_console():
    return FileResponse(ROOT / "app" / "developer.html", headers={"Cache-Control": "no-store"})
