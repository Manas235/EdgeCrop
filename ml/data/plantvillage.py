import csv
import json
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Literal, Mapping

from PIL import Image, UnidentifiedImageError
import torch
from torch import Tensor
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

from ml.configs.classification_config import ClassificationConfig


DatasetSplit = Literal["train", "validation", "test"]
VALID_SPLITS = frozenset({"train", "validation", "test"})
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
CLASS_MAPPING_FILENAME = "class_mapping.json"


class DatasetManifestError(ValueError):
    """Raised when a dataset manifest or its class mapping is invalid."""


class ImageReadError(RuntimeError):
    """Raised when a manifest image cannot be decoded."""


@dataclass(frozen=True)
class TrainingDataLoaders:
    train: DataLoader
    validation: DataLoader


def build_training_transform(
    image_size: tuple[int, int],
) -> transforms.Compose:
    return transforms.Compose(
        [
            transforms.Resize(image_size),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomRotation(degrees=10),
            transforms.ColorJitter(
                brightness=0.1,
                contrast=0.1,
                saturation=0.1,
                hue=0.02,
            ),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
        ]
    )


def build_evaluation_transform(
    image_size: tuple[int, int],
) -> transforms.Compose:
    return transforms.Compose(
        [
            transforms.Resize(image_size),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
        ]
    )


def load_class_to_index(
    config: ClassificationConfig,
) -> Mapping[str, int]:
    mapping_path = (
        config.dataset.prepared_manifest.parent / CLASS_MAPPING_FILENAME
    )
    if not mapping_path.is_file():
        raise DatasetManifestError(
            f"Saved class mapping is missing: {mapping_path}"
        )

    try:
        payload = json.loads(mapping_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise DatasetManifestError(
            f"Could not read saved class mapping {mapping_path}: {error}"
        ) from error

    saved_mapping = payload.get("class_to_index") if isinstance(payload, dict) else None
    if not isinstance(saved_mapping, dict):
        raise DatasetManifestError(
            f"Saved class mapping has no class_to_index object: {mapping_path}"
        )

    expected_mapping = {
        class_name: index
        for index, class_name in enumerate(config.dataset.class_names)
    }
    if saved_mapping != expected_mapping:
        raise DatasetManifestError(
            "Saved class mapping does not match the class order in the "
            f"prepared manifest: {mapping_path}"
        )

    saved_index_mapping = payload.get("index_to_class")
    expected_index_mapping = {
        str(index): class_name
        for index, class_name in enumerate(config.dataset.class_names)
    }
    if saved_index_mapping != expected_index_mapping:
        raise DatasetManifestError(
            "Saved index_to_class mapping does not match the prepared manifest: "
            f"{mapping_path}"
        )

    return MappingProxyType(expected_mapping)


def _resolve_image_path(dataset_root: Path, relative_path: str) -> Path:
    if not relative_path or "\\" in relative_path:
        raise DatasetManifestError(
            f"Manifest contains an empty or invalid relative image path: "
            f"{relative_path!r}"
        )

    path = PurePosixPath(relative_path)
    if path.is_absolute() or ".." in path.parts:
        raise DatasetManifestError(
            f"Manifest image path must remain inside the dataset root: "
            f"{relative_path!r}"
        )

    resolved_root = dataset_root.resolve()
    image_path = dataset_root.joinpath(*path.parts).resolve()
    try:
        image_path.relative_to(resolved_root)
    except ValueError as error:
        raise DatasetManifestError(
            f"Manifest image path resolves outside the dataset root: "
            f"{relative_path!r}"
        ) from error
    if not image_path.is_file():
        raise DatasetManifestError(
            f"Manifest image file is missing: {image_path}"
        )
    return image_path


def _read_rgb_image(image_path: Path, split: str) -> Image.Image:
    try:
        with Image.open(image_path) as source_image:
            rgb_image = source_image.convert("RGB")
            rgb_image.load()
            return rgb_image
    except (
        Image.DecompressionBombError,
        OSError,
        SyntaxError,
        UnidentifiedImageError,
        ValueError,
    ) as error:
        raise ImageReadError(
            f"Could not read image for split {split!r} at "
            f"{image_path}: {type(error).__name__}: {error}"
        ) from error


class PlantVillageDataset(Dataset[tuple[Tensor, int]]):
    def __init__(
        self,
        config: ClassificationConfig,
        split: DatasetSplit,
    ) -> None:
        if not isinstance(split, str) or split not in VALID_SPLITS:
            raise ValueError(
                f"Unsupported dataset split {split!r}; "
                f"expected one of {sorted(VALID_SPLITS)}."
            )

        self.config = config
        self.split: DatasetSplit = split
        self.dataset_root = config.dataset.root
        self.class_to_index = load_class_to_index(config)
        self.transform = (
            build_training_transform(config.training.image_size)
            if split == "train"
            else build_evaluation_transform(config.training.image_size)
        )
        self.image_paths: list[Path] = []
        self.relative_paths: list[str] = []
        self.labels: list[int] = []

        required_columns = {
            "relative_path",
            "split",
            "class_index",
            "class_label",
        }
        try:
            with config.dataset.prepared_manifest.open(
                "r",
                encoding="utf-8-sig",
                newline="",
            ) as manifest_file:
                reader = csv.DictReader(manifest_file)
                fieldnames = reader.fieldnames or []
                missing_columns = required_columns - set(fieldnames)
                if missing_columns:
                    raise DatasetManifestError(
                        "Prepared manifest is missing required columns: "
                        + ", ".join(sorted(missing_columns))
                    )

                seen_paths: dict[str, str] = {}
                for row_number, record in enumerate(reader, start=2):
                    if None in record or any(
                        record.get(column) is None for column in required_columns
                    ):
                        raise DatasetManifestError(
                            f"Malformed prepared manifest row {row_number}."
                        )

                    record_split = record["split"].strip()
                    if record_split not in VALID_SPLITS:
                        raise DatasetManifestError(
                            f"Unsupported split {record_split!r} "
                            f"at row {row_number}."
                        )
                    class_label = record["class_label"].strip()
                    if class_label not in self.class_to_index:
                        raise DatasetManifestError(
                            f"Unknown class label {class_label!r} "
                            f"at row {row_number}."
                        )
                    try:
                        recorded_class_index = int(record["class_index"])
                    except ValueError as error:
                        raise DatasetManifestError(
                            f"Invalid class_index at row {row_number}."
                        ) from error
                    if recorded_class_index != self.class_to_index[class_label]:
                        raise DatasetManifestError(
                            f"Class index mismatch for {class_label!r} "
                            f"at row {row_number}."
                        )

                    relative_path = record["relative_path"].strip()
                    path_key = relative_path.casefold()
                    if not relative_path:
                        raise DatasetManifestError(
                            f"Empty image path at row {row_number}."
                        )
                    previous_split = seen_paths.get(path_key)
                    if previous_split is not None:
                        raise DatasetManifestError(
                            f"Duplicate image path appears in splits "
                            f"{previous_split!r} and {record_split!r}: "
                            f"{relative_path}"
                        )
                    seen_paths[path_key] = record_split
                    if record_split != split:
                        continue

                    image_path = _resolve_image_path(
                        self.dataset_root,
                        relative_path,
                    )
                    self.relative_paths.append(relative_path)
                    self.image_paths.append(image_path)
                    self.labels.append(self.class_to_index[class_label])
        except OSError as error:
            raise DatasetManifestError(
                f"Could not read prepared manifest "
                f"{config.dataset.prepared_manifest}: {error}"
            ) from error

        expected_count = config.dataset.split_counts.get(split)
        if expected_count is None:
            raise DatasetManifestError(
                f"Configuration has no record count for split {split!r}."
            )
        if len(self.image_paths) != expected_count:
            raise DatasetManifestError(
                f"Expected {expected_count:,} {split} records from configuration; "
                f"found {len(self.image_paths):,}."
            )
        if not self.image_paths:
            raise DatasetManifestError(f"The {split!r} split is empty.")

    def __len__(self) -> int:
        return len(self.image_paths)

    def __getitem__(self, index: int) -> tuple[Tensor, int]:
        image = _read_rgb_image(self.image_paths[index], self.split)
        return self.transform(image), self.labels[index]


def _validate_num_workers(num_workers: int) -> None:
    if (
        isinstance(num_workers, bool)
        or not isinstance(num_workers, int)
        or num_workers < 0
    ):
        raise ValueError("num_workers must be a non-negative integer.")


def _make_dataloader(
    dataset: PlantVillageDataset,
    config: ClassificationConfig,
    *,
    shuffle: bool,
    num_workers: int,
    generator: torch.Generator | None = None,
) -> DataLoader:
    return DataLoader(
        dataset,
        batch_size=config.training.batch_size,
        shuffle=shuffle,
        num_workers=num_workers,
        pin_memory=config.training.device.type == "cuda",
        persistent_workers=num_workers > 0,
        drop_last=False,
        generator=generator,
    )


def create_training_dataloaders(
    config: ClassificationConfig,
    *,
    num_workers: int = 0,
) -> TrainingDataLoaders:
    _validate_num_workers(num_workers)
    train_dataset = PlantVillageDataset(config, config.training.train_split)
    validation_dataset = PlantVillageDataset(
        config,
        config.training.validation_split,
    )
    generator = torch.Generator()
    generator.manual_seed(config.training.random_seed)

    return TrainingDataLoaders(
        train=_make_dataloader(
            train_dataset,
            config,
            shuffle=True,
            num_workers=num_workers,
            generator=generator,
        ),
        validation=_make_dataloader(
            validation_dataset,
            config,
            shuffle=False,
            num_workers=num_workers,
        ),
    )


def create_test_dataloader(
    config: ClassificationConfig,
    *,
    num_workers: int = 0,
) -> DataLoader:
    _validate_num_workers(num_workers)
    test_dataset = PlantVillageDataset(config, "test")
    return _make_dataloader(
        test_dataset,
        config,
        shuffle=False,
        num_workers=num_workers,
    )
