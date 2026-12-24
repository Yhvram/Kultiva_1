"""Optional same-origin entry point for a checkout containing the website."""
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.main import app

ROOT = Path(__file__).resolve().parents[2]
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/app/{page}", include_in_schema=False)
def dashboard(page: str):
    if page not in {"access.html", "signup.html", "workspace.html", "farmer.html", "admin.html"}:
        raise HTTPException(404)
    return FileResponse(ROOT / "app" / page, headers={"Cache-Control": "no-store"})
