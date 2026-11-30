from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Uuid, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class FarmZone(TimestampMixin, Base):
    __tablename__ = "farm_zones"
    __table_args__ = (
        UniqueConstraint("farm_id", "name", name="uq_farm_zones_farm_name"),
        CheckConstraint(
            "area_hectares IS NULL OR area_hectares > 0",
            name="ck_farm_zones_positive_area",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    farm_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("farms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    area_hectares: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))

    farm: Mapped[Farm] = relationship(back_populates="zones")
    crops: Mapped[list[Crop]] = relationship(
        back_populates="zone",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
