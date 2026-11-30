from __future__ import annotations

import hashlib
import json
import pickle
import threading
import warnings
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from types import MappingProxyType
from typing import Any

import torch
from PIL import Image, UnidentifiedImageError

from ml.configs.classification_config import (
    ClassificationConfig,
    ClassificationDatasetConfig,
    ClassificationInferenceConfig,
    ClassificationTrainingConfig,
)
from ml.data.plantvillage import build_evaluation_transform
from ml.models.efficientnet_b0 import create_efficientnet_b0


ML_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHECKPOINT_PATH = (
    ML_ROOT
    / "checkpoints"
    / "plantvillage"
    / "finetune_v1"
    / "efficientnet_b0_finetune_v1_best.pt"
)
DEFAULT_CLASS_MAPPING_PATH = (
    ML_ROOT
    / "datasets"
    / "disease_classification"
    / "plantvillage"
    / "manifests"
    / "class_mapping.json"
)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_SIDE = 8192
MAX_IMAGE_PIXELS = 20_000_000
EXPECTED_CLASS_COUNT = 38
SUPPORTED_MIME_TYPES = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}


class WorkerError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


class ImageInputError(WorkerError):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(status_code, code, message)


class ModelLoadError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class ClassEntry:
    index: int
    label: str
    crop: str
    disease: str


def _read_class_mapping(path: Path) -> tuple[tuple[ClassEntry, ...], dict[str, int]]:
    try:
        with path.open(encoding="utf-8") as file:
            payload = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ModelLoadError(
            "CLASS_MAPPING_UNAVAILABLE",
            "The classifier class mapping could not be loaded.",
        ) from error

    if not isinstance(payload, dict):
        raise ModelLoadError(
            "INVALID_CLASS_MAPPING",
            "The classifier class mapping is invalid.",
        )

    class_to_index = payload.get("class_to_index")
    index_to_class = payload.get("index_to_class")
    classes = payload.get("classes")
    if (
        not isinstance(class_to_index, dict)
        or not isinstance(index_to_class, dict)
        or not isinstance(classes, list)
        or len(classes) != EXPECTED_CLASS_COUNT
    ):
        raise ModelLoadError(
            "INVALID_CLASS_MAPPING",
            "The classifier class mapping is invalid.",
        )

    entries: list[ClassEntry] = []
    for expected_index, item in enumerate(classes):
        if not isinstance(item, dict):
            raise ModelLoadError(
                "INVALID_CLASS_MAPPING",
                "The classifier class mapping is invalid.",
            )
        index = item.get("index")
        label = item.get("label")
        crop = item.get("crop")
        disease = item.get("disease")
        if (
            isinstance(index, bool)
            or index != expected_index
            or not isinstance(label, str)
            or not label
            or not isinstance(crop, str)
            or not crop
            or not isinstance(disease, str)
            or not disease
        ):
            raise ModelLoadError(
                "INVALID_CLASS_MAPPING",
                "The classifier class mapping is invalid.",
            )
        if class_to_index.get(label) != index:
            raise ModelLoadError(
                "INVALID_CLASS_MAPPING",
                "The classifier class mapping is inconsistent.",
            )
        if index_to_class.get(str(index)) != label:
            raise ModelLoadError(
                "INVALID_CLASS_MAPPING",
                "The classifier class mapping is inconsistent.",
            )
        entries.append(ClassEntry(index, label, crop, disease))

    if len(class_to_index) != EXPECTED_CLASS_COUNT or len(index_to_class) != EXPECTED_CLASS_COUNT:
        raise ModelLoadError(
            "INVALID_CLASS_MAPPING",
            "The classifier class mapping is invalid.",
        )
    return tuple(entries), class_to_index


def _resolve_device(preference: str) -> torch.device:
    if preference == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if preference == "cpu":
        return torch.device("cpu")
    if preference == "cuda" and torch.cuda.is_available():
        return torch.device("cuda")
    if preference == "cuda":
        raise ModelLoadError(
            "DEVICE_UNAVAILABLE",
            "CUDA was requested but is not available.",
        )
    raise ModelLoadError(
        "INVALID_DEVICE",
        "The configured inference device is invalid.",
    )


def _checkpoint_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as file:
            for block in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as error:
        raise ModelLoadError(
            "CHECKPOINT_UNAVAILABLE",
            "The classifier checkpoint could not be read.",
        ) from error
    return digest.hexdigest()


class InferenceWorker:
    def __init__(
        self,
        *,
        model: torch.nn.Module,
        device: torch.device,
        image_size: tuple[int, int],
        classes: tuple[ClassEntry, ...],
        model_identifier: str,
    ) -> None:
        self.model = model
        self.device = device
        self.classes = classes
        self.model_identifier = model_identifier
        self.transform = build_evaluation_transform(image_size)
        self._inference_slot = threading.BoundedSemaphore(1)

    @classmethod
    def load(
        cls,
        *,
        checkpoint_path: str | Path = DEFAULT_CHECKPOINT_PATH,
        class_mapping_path: str | Path = DEFAULT_CLASS_MAPPING_PATH,
        device_preference: str = "auto",
    ) -> InferenceWorker:
        checkpoint_path = Path(checkpoint_path)
        class_mapping_path = Path(class_mapping_path)
        device = _resolve_device(device_preference)
        classes, expected_mapping = _read_class_mapping(class_mapping_path)

        try:
            payload = torch.load(
                checkpoint_path,
                map_location="cpu",
                weights_only=True,
            )
        except (
            OSError,
            RuntimeError,
            TypeError,
            ValueError,
            pickle.UnpicklingError,
        ) as error:
            raise ModelLoadError(
                "CHECKPOINT_UNAVAILABLE",
                "The classifier checkpoint could not be safely loaded.",
            ) from error

        if not isinstance(payload, dict):
            raise ModelLoadError(
                "INVALID_CHECKPOINT",
                "The classifier checkpoint has an invalid format.",
            )
        model_config = payload.get("model_config")
        checkpoint_mapping = payload.get("class_to_index")
        state_dict = payload.get("model_state_dict")
        if (
            not isinstance(model_config, dict)
            or not isinstance(checkpoint_mapping, dict)
            or not isinstance(state_dict, dict)
        ):
            raise ModelLoadError(
                "INVALID_CHECKPOINT",
                "The classifier checkpoint is missing required metadata.",
            )
        if checkpoint_mapping != expected_mapping:
            raise ModelLoadError(
                "CLASS_MAPPING_MISMATCH",
                "The checkpoint class mapping does not match the configured mapping.",
            )

        model_name = model_config.get("model_name")
        num_classes = model_config.get("num_classes")
        image_size = model_config.get("image_size")
        if (
            model_name != "efficientnet_b0"
            or num_classes != EXPECTED_CLASS_COUNT
            or image_size != [224, 224]
        ):
            raise ModelLoadError(
                "MODEL_CONFIG_MISMATCH",
                "The checkpoint model configuration is not supported.",
            )

        names = tuple(entry.label for entry in classes)
        dataset_config = ClassificationDatasetConfig(
            root=ML_ROOT / "datasets" / "disease_classification" / "plantvillage",
            original_manifest=ML_ROOT / "datasets" / "disease_classification" / "plantvillage" / "manifests" / "dataset_manifest.csv",
            prepared_manifest=ML_ROOT / "datasets" / "disease_classification" / "plantvillage" / "manifests" / "training_manifest.csv",
            class_names=names,
            split_counts=MappingProxyType({}),
        )
        training_config = ClassificationTrainingConfig(
            model_name=model_name,
            num_classes=num_classes,
            image_size=(224, 224),
            batch_size=1,
            optimizer="AdamW",
            learning_rate=0.00001,
            weight_decay=0.0,
            epochs=1,
            random_seed=42,
            mixed_precision=False,
            device=torch.device("cpu"),
            dataset_root=dataset_config.root,
            manifest_path=dataset_config.prepared_manifest,
        )
        inference_config = ClassificationInferenceConfig(
            model_name=model_name,
            num_classes=num_classes,
            image_size=(224, 224),
            device=device,
            class_names=names,
            checkpoint_path=checkpoint_path,
        )
        config = ClassificationConfig(
            dataset=dataset_config,
            training=training_config,
            inference=inference_config,
        )

        try:
            model = create_efficientnet_b0(
                config,
                pretrained=False,
                device="cpu",
            )
            model.load_state_dict(state_dict, strict=True)
            model.to(device)
            model.eval()
        except (RuntimeError, TypeError, ValueError) as error:
            raise ModelLoadError(
                "MODEL_INITIALIZATION_FAILED",
                "The classifier model could not be initialized from the checkpoint.",
            ) from error

        checksum = _checkpoint_sha256(checkpoint_path)
        identifier = f"efficientnet_b0-finetune_v1-{checksum[:12]}"
        return cls(
            model=model,
            device=device,
            image_size=(224, 224),
            classes=classes,
            model_identifier=identifier,
        )

    def predict(self, image_bytes: bytes, content_type: str) -> dict[str, Any]:
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise ImageInputError(
                413,
                "IMAGE_TOO_LARGE",
                "The image exceeds the 10 MiB size limit.",
            )
        if not self._inference_slot.acquire(blocking=False):
            raise WorkerError(
                429,
                "INFERENCE_BUSY",
                "The inference worker is busy. Retry shortly.",
            )

        try:
            tensor = self._decode_and_transform(image_bytes, content_type)
            try:
                with torch.inference_mode():
                    logits = self.model(tensor.unsqueeze(0).to(self.device))
                    if (
                        not isinstance(logits, torch.Tensor)
                        or logits.ndim != 2
                        or tuple(logits.shape) != (1, EXPECTED_CLASS_COUNT)
                        or not bool(torch.isfinite(logits).all())
                    ):
                        raise WorkerError(
                            503,
                            "INVALID_MODEL_OUTPUT",
                            "The classifier returned an invalid result.",
                        )
                    probabilities = torch.softmax(logits[0].float(), dim=0).cpu()
            except torch.cuda.OutOfMemoryError as error:
                if self.device.type == "cuda":
                    torch.cuda.empty_cache()
                raise WorkerError(
                    503,
                    "INFERENCE_MEMORY_UNAVAILABLE",
                    "The inference device is out of memory.",
                ) from error
            except (RuntimeError, TypeError, ValueError) as error:
                raise WorkerError(
                    503,
                    "INFERENCE_FAILED",
                    "The classifier could not process this image.",
                ) from error

            confidence_values, class_indices = torch.topk(
                probabilities,
                k=5,
                largest=True,
                sorted=True,
            )
            top_five = []
            for confidence, class_index in zip(
                confidence_values.tolist(),
                class_indices.tolist(),
                strict=True,
            ):
                entry = self.classes[class_index]
                top_five.append(
                    {
                        "class_index": entry.index,
                        "class_label": entry.label,
                        "crop_name": entry.crop,
                        "disease_name": entry.disease,
                        "confidence": float(confidence),
                    }
                )

            predicted = top_five[0]
            return {
                "predicted_class_index": predicted["class_index"],
                "predicted_class_label": predicted["class_label"],
                "crop_name": predicted["crop_name"],
                "disease_name": predicted["disease_name"],
                "confidence": predicted["confidence"],
                "top_five": top_five,
                "model_identifier": self.model_identifier,
            }
        finally:
            self._inference_slot.release()

    def _decode_and_transform(self, image_bytes: bytes, content_type: str) -> torch.Tensor:
        if content_type not in SUPPORTED_MIME_TYPES:
            raise ImageInputError(
                415,
                "UNSUPPORTED_MEDIA_TYPE",
                "Only JPEG, PNG, and WebP images are supported.",
            )
        if not image_bytes:
            raise ImageInputError(
                400,
                "EMPTY_IMAGE",
                "The uploaded image is empty.",
            )
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise ImageInputError(
                413,
                "IMAGE_TOO_LARGE",
                "The image exceeds the 10 MiB size limit.",
            )

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(image_bytes)) as source:
                    image_format = source.format
                    width, height = source.size
                    if image_format not in SUPPORTED_MIME_TYPES.values():
                        raise ImageInputError(
                            415,
                            "UNSUPPORTED_IMAGE",
                            "Only JPEG, PNG, and WebP image content is supported.",
                        )
                    if SUPPORTED_MIME_TYPES[content_type] != image_format:
                        raise ImageInputError(
                            415,
                            "CONTENT_TYPE_MISMATCH",
                            "The image content does not match its content type.",
                        )
                    if (
                        width <= 0
                        or height <= 0
                        or width > MAX_IMAGE_SIDE
                        or height > MAX_IMAGE_SIDE
                        or width * height > MAX_IMAGE_PIXELS
                    ):
                        raise ImageInputError(
                            413,
                            "IMAGE_DIMENSIONS_TOO_LARGE",
                            "The image dimensions exceed the supported limit.",
                        )
                    source.verify()

                with Image.open(BytesIO(image_bytes)) as source:
                    image = source.convert("RGB")
                    image.load()
        except ImageInputError:
            raise
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            OSError,
            SyntaxError,
            UnidentifiedImageError,
            ValueError,
        ) as error:
            raise ImageInputError(
                415,
                "INVALID_IMAGE",
                "The uploaded file is not a valid supported image.",
            ) from error

        return self.transform(image)
