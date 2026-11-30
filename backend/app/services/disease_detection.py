import logging
from io import BytesIO
import warnings

import httpx
from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.disease_detection import (
    DiseaseDetectionPrediction,
    DiseaseDetectionStatus,
    InferenceWorkerReadiness,
)


MAX_IMAGE_BYTES = 10 * 1024 * 1024
SUPPORTED_IMAGE_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
IMAGE_MIME_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}
logger = logging.getLogger(__name__)


class InvalidImageError(ValueError):
    pass


class DiseaseDetectionServiceError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


def _create_worker_client() -> httpx.AsyncClient:
    connect_timeout = settings.inference_worker_connect_timeout
    read_timeout = settings.inference_worker_read_timeout
    return httpx.AsyncClient(
        base_url=f"{settings.inference_worker_url.rstrip('/')}/",
        timeout=httpx.Timeout(
            connect=connect_timeout,
            read=read_timeout,
            write=connect_timeout,
            pool=connect_timeout,
        ),
        follow_redirects=False,
    )


def _worker_error_code(response: httpx.Response) -> str | None:
    try:
        payload = response.json()
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    return code if isinstance(code, str) else None


def _raise_worker_transport_error(error: httpx.RequestError) -> None:
    if isinstance(error, httpx.ConnectTimeout):
        raise DiseaseDetectionServiceError(
            504,
            "WORKER_CONNECT_TIMEOUT",
            "The inference worker connection timed out.",
        ) from error
    if isinstance(error, httpx.ReadTimeout):
        raise DiseaseDetectionServiceError(
            504,
            "WORKER_PREDICTION_TIMEOUT",
            "The inference worker did not finish in time.",
        ) from error
    if isinstance(error, httpx.TimeoutException):
        raise DiseaseDetectionServiceError(
            504,
            "WORKER_TIMEOUT",
            "The inference worker request timed out.",
        ) from error
    raise DiseaseDetectionServiceError(
        503,
        "WORKER_UNAVAILABLE",
        "The inference worker is unavailable.",
    ) from error


async def _worker_request(
    method: str,
    path: str,
    *,
    image_bytes: bytes | None = None,
    content_type: str | None = None,
) -> httpx.Response:
    try:
        async with _create_worker_client() as client:
            if method == "POST":
                return await client.post(
                    path,
                    content=image_bytes,
                    headers={"Content-Type": content_type or ""},
                )
            return await client.get(path)
    except httpx.RequestError as error:
        _raise_worker_transport_error(error)


async def get_disease_detection_status() -> DiseaseDetectionStatus:
    try:
        response = await _worker_request("GET", "ready")
    except DiseaseDetectionServiceError:
        return DiseaseDetectionStatus(
            status="worker_unavailable",
            model_configured=False,
            message="The inference worker is unavailable.",
        )

    if response.status_code == 503 and _worker_error_code(response) == "MODEL_NOT_READY":
        return DiseaseDetectionStatus(
            status="model_not_configured",
            model_configured=False,
            message="The inference worker is running, but its model is not ready.",
        )
    if response.status_code != 200:
        return DiseaseDetectionStatus(
            status="worker_unavailable",
            model_configured=False,
            message="The inference worker did not return a valid readiness response.",
        )

    try:
        InferenceWorkerReadiness.model_validate(response.json())
    except (ValueError, ValidationError):
        return DiseaseDetectionStatus(
            status="worker_unavailable",
            model_configured=False,
            message="The inference worker did not return a valid readiness response.",
        )
    return DiseaseDetectionStatus(
        status="model_ready",
        model_configured=True,
        message="The disease-detection model is ready.",
    )


async def predict_disease(
    image_bytes: bytes,
    content_type: str,
) -> DiseaseDetectionPrediction:
    response = await _worker_request(
        "POST",
        "predict",
        image_bytes=image_bytes,
        content_type=content_type,
    )
    if response.status_code == 429:
        raise DiseaseDetectionServiceError(
            429,
            "WORKER_BUSY",
            "The inference worker is busy. Retry shortly.",
        )
    if response.status_code == 503:
        code = _worker_error_code(response)
        if code == "MODEL_NOT_READY":
            raise DiseaseDetectionServiceError(
                503,
                "MODEL_NOT_READY",
                "The disease-detection model is not ready.",
            )
        raise DiseaseDetectionServiceError(
            503,
            "WORKER_UNAVAILABLE",
            "The inference worker is unavailable.",
        )
    if response.status_code != 200:
        raise DiseaseDetectionServiceError(
            502,
            "INVALID_WORKER_RESPONSE",
            "The inference worker rejected the validated request.",
        )

    try:
        return DiseaseDetectionPrediction.model_validate(response.json())
    except (ValueError, ValidationError) as error:
        raise DiseaseDetectionServiceError(
            502,
            "INVALID_WORKER_RESPONSE",
            "The inference worker returned an invalid prediction.",
        ) from error


def validate_image_content(image_bytes: bytes) -> str:
    if not image_bytes:
        raise InvalidImageError("The uploaded image is empty.")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                image_format = image.format
                if image_format not in SUPPORTED_IMAGE_FORMATS:
                    raise InvalidImageError(
                        "Only JPEG, PNG, and WebP images are supported."
                    )
                image.verify()

            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
        return IMAGE_MIME_TYPES[image_format]
    except InvalidImageError:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        SyntaxError,
        UnidentifiedImageError,
        ValueError,
    ) as exc:
        raise InvalidImageError(
            "The uploaded file is not a valid supported image."
        ) from exc
