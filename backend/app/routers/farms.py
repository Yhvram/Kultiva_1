from app.config import settings
from app.recommendations import Recommendation
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import staff_or_farmer, grant
from app.controls import controls
from app.models import Farm, FarmMembership, User
from app.schemas import FarmResponse

router = APIRouter(prefix="/farms", tags=["farms"])


def farm_reader(user: User = Depends(staff_or_farmer)):
    if user.role == "developer":
        grant(user, "farms")
    return user


def accessible_farms(user: User):
    query = select(Farm)
    if user.role == "admin":
        return query.where(Farm.monitor_id == user.id)
    if user.role == "developer":
        return query
    return query.join(FarmMembership).where(FarmMembership.user_id == user.id)


@router.get("", response_model=list[FarmResponse])
def list_accessible_farms(db: Session = Depends(get_db), user: User = Depends(farm_reader)):
    return db.scalars(accessible_farms(user).order_by(Farm.id)).all()


@router.get("/{farm_id}", response_model=FarmResponse)
def get_farm(farm_id: int, db: Session = Depends(get_db), user: User = Depends(farm_reader)):
    # Missing and inaccessible farms must produce the same response.
    farm = db.scalar(accessible_farms(user).where(Farm.id == farm_id))
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found")
    return farm


@router.get("/{farm_id}/recommendations", response_model=Recommendation)
def recommendation(farm: Farm = Depends(get_farm), db: Session = Depends(get_db)):
    policy = controls(db)
    if not policy.recommendations:
        raise HTTPException(503, "Recommendations are paused.")
    directory = settings.brain_plan_dir
    if directory is not None:
        try:
            with (directory / f"{farm.id}.json").open("rb") as stream:
                raw = stream.read(65537)
            if len(raw) <= 65536:
                plan = Recommendation.model_validate_json(raw)
                if (plan.farm_id == farm.id and plan.current()
                        and (not policy.model_version or policy.model_version == plan.model_version)):
                    return plan
        except (OSError, ValueError, OverflowError):
            pass
    raise HTTPException(status_code=503, detail="No current irrigation estimate available")
