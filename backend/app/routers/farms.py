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


@router.get("", response_model=list[FarmResponse])
def list_accessible_farms(db: Session = Depends(get_db), user: User = Depends(farm_reader)):
    # Platform admins can see all farms. Farmers can only see farms assigned to them.
    if user.role in {"admin", "developer"}:
        query = select(Farm).order_by(Farm.id)
    else:
        query = (
            select(Farm)
            .join(FarmMembership, FarmMembership.farm_id == Farm.id)
            .where(FarmMembership.user_id == user.id)
            .order_by(Farm.id)
        )
    return list(db.scalars(query).all())


@router.get("/{farm_id}", response_model=FarmResponse)
def get_farm(farm_id: int, db: Session = Depends(get_db), user: User = Depends(farm_reader)):
    farm = db.get(Farm, farm_id)
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found")
    if user.role == "farmer":
        membership = db.scalar(select(FarmMembership).where(
            FarmMembership.user_id == user.id,
            FarmMembership.farm_id == farm_id,
        ))
        if membership is None:
            # Return 404 rather than disclose that another tenant's farm exists.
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
