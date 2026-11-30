from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.crop import Crop
from app.models.farm import Farm
from app.models.farm_zone import FarmZone
from app.models.user import User
from app.schemas.crop import CropRead


router = APIRouter(prefix="/crops", tags=["crops"])


@router.get("/{crop_id}", response_model=CropRead)
def read_crop(
    crop_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Crop:
    statement = (
        select(Crop)
        .join(FarmZone, Crop.zone_id == FarmZone.id)
        .join(Farm, FarmZone.farm_id == Farm.id)
        .where(Crop.id == crop_id, Farm.owner_id == user.id)
    )
    crop = session.scalar(statement)
    if crop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crop not found.",
        )
    return crop
