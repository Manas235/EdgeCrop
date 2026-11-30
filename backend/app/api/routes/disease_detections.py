import logging

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.core.security import get_current_user
from app.models.user import User
from app.schemas.disease_detection import (
    DiseaseDetectionPrediction,
    DiseaseDetectionStatus,
)
from app.services.disease_detection import (
    MAX_IMAGE_BYTES,
    DiseaseDetectionServiceError,
    InvalidImageError,
    get_disease_detection_status,
    predict_disease,
    validate_image_content,
)


router = APIRouter(prefix="/disease-detections", tags=["disease detection"])
logger = logging.getLogger(__name__)


@router.get("/status", response_model=DiseaseDetectionStatus)
async def read_disease_detection_status() -> DiseaseDetectionStatus:
    return await get_disease_detection_status()


@router.post("", response_model=DiseaseDetectionPrediction)
async def submit_disease_detection(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
) -> DiseaseDetectionPrediction:
    try:
        image_bytes = await file.read(MAX_IMAGE_BYTES + 1)
    finally:
        await file.close()

    if not image_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "EMPTY_IMAGE", "message": "The uploaded image is empty."},
        )
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "code": "IMAGE_TOO_LARGE",
                "message": "The uploaded image exceeds the 10 MiB size limit.",
            },
        )

    try:
        content_type = validate_image_content(image_bytes)
    except InvalidImageError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={"code": "INVALID_IMAGE", "message": str(exc)},
        ) from exc

    try:
        return await predict_disease(image_bytes, content_type)
    except DiseaseDetectionServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    except Exception as exc:
        logger.error(
            "Unexpected disease-detection failure (%s).",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "code": "DISEASE_DETECTION_FAILED",
                "message": "The disease-detection request could not be completed.",
            },
        ) from exc
