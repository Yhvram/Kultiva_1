"""Farmer-confirmed Andhra Pradesh survey references and map pins."""
from hashlib import sha256
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.controls import writable
from app.database import get_db
from app.dependencies import staff_or_farmer
from app.models import AccountLink, Farm, FarmMembership, User

router = APIRouter(prefix="/parcels")
District = Literal["Alluri Sitharama Raju", "Anakapalli", "Ananthapur", "Annamayya", "Bapatla", "Chittoor",
                   "Dr B R Ambedkar Konaseema", "East Godavari", "Eluru", "Guntur", "Kakinada", "Krishna",
                   "Kurnool", "Nandyal", "NTR", "Palnadu", "Parvathipuram Manyam", "Prakasam", "Markapuram",
                   "Polavaram", "Sri Potti Sriramulu Nellore", "Sri Sathya Sai", "Srikakulam",
                   "Tirupati", "Visakhapatnam", "Vizianagaram", "West Godavari", "YSR Kadapa"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=65, pattern=r"^[^\x00-\x1f]+$")]


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    district: District
    mandal: Text
    village: Text
    survey: Text
    land_use: Literal["Cultivable", "Vegetable cultivation"]
    latitude: float = Field(ge=12.5, le=19.95)
    longitude: float = Field(ge=76.7, le=85)
    confirmed: Literal[True]
    regional_parcel_id: int | None = Field(None, gt=0)
    farm_id: int | None = Field(None, gt=0)
    farm_name: str | None = Field(None, min_length=1, max_length=160)
    farmer_id: int | None = Field(None, gt=0)


@router.post("", dependencies=[Depends(writable)])
def submit_parcel(data: Submission, user: User = Depends(staff_or_farmer), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.id == user.id).with_for_update())
    actor = user
    staff = actor.role in ("admin", "developer")
    if staff:
        user = db.scalar(select(User).where(User.id == data.farmer_id, User.role == "farmer",
                         User.is_active, User.id.not_in(select(AccountLink.user_id).where(AccountLink.pending))).with_for_update())
        if not user:
            raise HTTPException(422, "Select a registered farmer.")
    elif data.farmer_id is not None:
        raise HTTPException(403, "Staff access required.")
    if user.role != "farmer" or not user.is_active:
        raise HTTPException(403, "Farmer access required.")
    parts = (str(user.id), data.district, data.mandal, data.village, data.survey)
    key = sha256("\x00".join(p.casefold() for p in parts).encode()).hexdigest()
    details = data.model_dump(exclude_none=True, exclude={"confirmed", "farmer_id", "farm_id", "farm_name"})
    if data.farm_id:
        farm = db.scalar(select(Farm).join(FarmMembership).where(Farm.id == data.farm_id,
                         FarmMembership.user_id == user.id).with_for_update())
        if not farm or (staff and farm.monitor_id != actor.id):
            raise HTTPException(404, "Assigned farm not found for this farmer.")
        stored = dict(farm.parcel or {})
        parcels = ([{k:v for k,v in stored.items() if k != "additional"}] if stored else []) + stored.get("additional", [])
        reference = ("district", "mandal", "village", "survey")
        for parcel in parcels:
            if all(parcel[k].casefold() == details[k].casefold() for k in reference):
                if parcel != details:
                    raise HTTPException(409, "Survey already saved with different details.")
                return {"id":farm.id}
        farm.parcel = {**stored, "additional":[*stored.get("additional", []), details]} if stored else details
        record_audit(db, actor, "farm.parcel.added", "farm", farm.id)
        db.commit()
        return {"id":farm.id}
    existing = db.scalar(select(Farm).where(Farm.submission_key == key))
    if existing:
        if staff and existing.monitor_id != actor.id:
            raise HTTPException(409, "This parcel is already registered. Ask a developer to assign monitoring.")
        if ({k:v for k,v in existing.parcel.items() if k != "additional"} != details
                or (data.farm_name and data.farm_name != existing.name)):
            raise HTTPException(409, "This survey was already submitted with different details.")
        return {"id": existing.id}
    farm = Farm(name=data.farm_name or f"{data.village} · {data.survey}", location=f"{data.village}, {data.mandal}, {data.district}",
                parcel=details, submission_key=key, monitor_id=actor.id if staff else None)
    db.add(farm)
    db.flush()
    db.add(FarmMembership(user_id=user.id, farm_id=farm.id))
    record_audit(db, actor, "farm.parcel.submitted", "farm", farm.id)
    db.commit()
    return {"id": farm.id}
