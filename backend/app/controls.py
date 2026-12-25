from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import PlatformControls


def controls(db: Session) -> PlatformControls:
    row = db.get(PlatformControls, 1)
    if not row:
        raise HTTPException(503, "Platform configuration unavailable.")
    return row


def writable(db: Session = Depends(get_db)):
    if controls(db).maintenance:
        raise HTTPException(503, "Maintenance in progress. Changes are temporarily paused.")


def registration_open(db: Session):
    writable(db)
    if not controls(db).registration:
        raise HTTPException(503, "New accounts are temporarily paused.")
