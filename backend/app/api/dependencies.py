from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.farm import Farm
from app.models.user import User


def get_owned_farm(
    farm_id: UUID,
    user: User = Depends(get_current_user),
    session: Session = Depends(get_db),
) -> Farm:
    farm = session.scalar(
        select(Farm).where(Farm.id == farm_id, Farm.owner_id == user.id)
    )
    if farm is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Farm not found.",
        )
    return farm
