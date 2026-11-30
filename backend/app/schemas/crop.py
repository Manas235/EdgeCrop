from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CropCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    zone_id: UUID
    name: str = Field(min_length=1, max_length=120)
    variety: str | None = Field(default=None, max_length=120)
    growth_stage: str | None = Field(default=None, max_length=80)
    planted_on: date | None = None
    expected_harvest_on: date | None = None

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("variety", "growth_stage", mode="before")
    @classmethod
    def normalize_optional_text(cls, value: Any) -> Any:
        return value.strip() or None if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_harvest_date(self) -> "CropCreate":
        if (
            self.planted_on is not None
            and self.expected_harvest_on is not None
            and self.expected_harvest_on < self.planted_on
        ):
            raise ValueError("Expected harvest date must be on or after planting date.")
        return self


class CropRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    zone_id: UUID
    name: str
    variety: str | None
    growth_stage: str | None
    planted_on: date | None
    expected_harvest_on: date | None
    created_at: datetime
    updated_at: datetime
