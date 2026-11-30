from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_owned_farm
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.crop import Crop
from app.models.farm import Farm
from app.models.farm_zone import FarmZone
from app.models.user import User
from app.schemas.crop import CropCreate, CropRead
from app.schemas.farm import FarmCreate, FarmRead
from app.schemas.farm_zone import FarmZoneCreate, FarmZoneRead


router = APIRouter(prefix="/farms", tags=["farms"])


@router.get("", response_model=list[FarmRead])
def list_farms(
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> list[Farm]:
    statement = (
        select(Farm)
        .where(Farm.owner_id == user.id)
        .order_by(Farm.created_at.desc(), Farm.name.asc())
    )
    return list(session.scalars(statement).all())


@router.post("", response_model=FarmRead, status_code=status.HTTP_201_CREATED)
def create_farm(
    payload: FarmCreate,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Farm:
    farm = Farm(owner_id=user.id, name=payload.name, location=payload.location)
    session.add(farm)
    try:
        session.commit()
        session.refresh(farm)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a farm with this name.",
        ) from exc
    return farm


@router.get("/{farm_id}/zones", response_model=list[FarmZoneRead])
def list_farm_zones(
    farm: Farm = Depends(get_owned_farm),
    session: Session = Depends(get_db),
) -> list[FarmZone]:
    statement = (
        select(FarmZone)
        .where(FarmZone.farm_id == farm.id)
        .order_by(FarmZone.created_at.desc(), FarmZone.name.asc())
    )
    return list(session.scalars(statement).all())


@router.post(
    "/{farm_id}/zones",
    response_model=FarmZoneRead,
    status_code=status.HTTP_201_CREATED,
)
def create_farm_zone(
    payload: FarmZoneCreate,
    farm: Farm = Depends(get_owned_farm),
    session: Session = Depends(get_db),
) -> FarmZone:
    zone = FarmZone(
        farm_id=farm.id,
        name=payload.name,
        area_hectares=payload.area_hectares,
    )
    session.add(zone)
    try:
        session.commit()
        session.refresh(zone)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A zone with this name already exists for the farm.",
        ) from exc
    return zone


@router.get("/{farm_id}/crops", response_model=list[CropRead])
def list_farm_crops(
    farm: Farm = Depends(get_owned_farm),
    session: Session = Depends(get_db),
) -> list[Crop]:
    statement = (
        select(Crop)
        .join(FarmZone, Crop.zone_id == FarmZone.id)
        .where(FarmZone.farm_id == farm.id)
        .order_by(Crop.created_at.desc(), Crop.name.asc())
    )
    return list(session.scalars(statement).all())


@router.post(
    "/{farm_id}/crops",
    response_model=CropRead,
    status_code=status.HTTP_201_CREATED,
)
def create_farm_crop(
    payload: CropCreate,
    farm: Farm = Depends(get_owned_farm),
    session: Session = Depends(get_db),
) -> Crop:
    zone = session.scalar(
        select(FarmZone).where(
            FarmZone.id == payload.zone_id,
            FarmZone.farm_id == farm.id,
        )
    )
    if zone is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Zone not found for this farm.",
        )

    crop = Crop(
        zone_id=zone.id,
        name=payload.name,
        variety=payload.variety,
        growth_stage=payload.growth_stage,
        planted_on=payload.planted_on,
        expected_harvest_on=payload.expected_harvest_on,
    )
    session.add(crop)
    try:
        session.commit()
        session.refresh(crop)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The crop could not be saved because its data conflicts with farm records.",
        ) from exc
    return crop
