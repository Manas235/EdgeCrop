from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator


class DiseaseDetectionStatus(BaseModel):
    status: Literal["model_not_configured", "model_ready", "worker_unavailable"]
    model_configured: bool
    message: str


class DiseaseDetectionClassPrediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_index: int = Field(strict=True, ge=0, le=37)
    class_label: str = Field(min_length=1)
    crop_name: str = Field(min_length=1)
    disease_name: str = Field(min_length=1)
    confidence: FiniteFloat = Field(ge=0, le=1)


class DiseaseDetectionPrediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    predicted_class_index: int = Field(strict=True, ge=0, le=37)
    predicted_class_label: str = Field(min_length=1)
    crop_name: str = Field(min_length=1)
    disease_name: str = Field(min_length=1)
    confidence: FiniteFloat = Field(ge=0, le=1)
    top_five: list[DiseaseDetectionClassPrediction] = Field(min_length=5, max_length=5)
    model_identifier: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_prediction_consistency(self) -> DiseaseDetectionPrediction:
        top_classes = [prediction.class_index for prediction in self.top_five]
        if len(set(top_classes)) != 5:
            raise ValueError("Top predictions must have unique class indexes.")

        first_prediction = self.top_five[0]
        if (
            self.predicted_class_index != first_prediction.class_index
            or self.predicted_class_label != first_prediction.class_label
            or self.crop_name != first_prediction.crop_name
            or self.disease_name != first_prediction.disease_name
            or self.confidence != first_prediction.confidence
        ):
            raise ValueError("The predicted class must match the first top prediction.")

        if any(
            earlier.confidence < later.confidence
            for earlier, later in zip(self.top_five, self.top_five[1:])
        ):
            raise ValueError("Top predictions must be sorted by confidence.")
        return self


class InferenceWorkerReadiness(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ready"]
    model_identifier: str = Field(min_length=1)
    device: Literal["cpu", "cuda"]
