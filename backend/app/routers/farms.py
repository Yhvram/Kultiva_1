from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Farm, FarmMembership, User
from app.schemas import FarmResponse

router = APIRouter(prefix="/farms", tags=["farms"])


@router.get("", response_model=list[FarmResponse])
def list_accessible_farms(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    # Platform admins can see all farms. Farmers can only see farms assigned to them.
    if user.role == "admin":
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
def get_farm(farm_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    farm = db.get(Farm, farm_id)
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found")
    if user.role != "admin":
        membership = db.scalar(select(FarmMembership).where(
            FarmMembership.user_id == user.id,
            FarmMembership.farm_id == farm_id,
        ))
        if membership is None:
            # Return 404 rather than disclose that another tenant's farm exists.
            raise HTTPException(status_code=404, detail="Farm not found")
    return farm
