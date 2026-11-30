from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Crop(TimestampMixin, Base):
    __tablename__ = "crops"
    __table_args__ = (
        CheckConstraint(
            "expected_harvest_on IS NULL OR planted_on IS NULL "
            "OR expected_harvest_on >= planted_on",
            name="ck_crops_harvest_on_or_after_planting",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    zone_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("farm_zones.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    variety: Mapped[str | None] = mapped_column(String(120))
    growth_stage: Mapped[str | None] = mapped_column(String(80))
    planted_on: Mapped[date | None] = mapped_column(Date)
    expected_harvest_on: Mapped[date | None] = mapped_column(Date)

    zone: Mapped[FarmZone] = relationship(back_populates="crops")
