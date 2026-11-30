import csv
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Literal, Mapping, TypeAlias

import torch


ML_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = (
    ML_ROOT / "datasets" / "disease_classification" / "plantvillage"
).resolve()
ORIGINAL_MANIFEST_PATH = DATASET_ROOT / "manifests" / "dataset_manifest.csv"
PREPARED_MANIFEST_PATH = DATASET_ROOT / "manifests" / "training_manifest.csv"
DEFAULT_CHECKPOINT_PATH = (
    ML_ROOT / "checkpoints" / "plantvillage" / "efficientnet_b0_best.pt"
).resolve()

EXPECTED_CLASS_COUNT = 38
EXPECTED_ORIGINAL_SPLIT_COUNTS = {"train": 43_596, "test": 10_709}
EXPECTED_PREPARED_SPLIT_COUNTS = {
    "train": 39_236,
    "validation": 4_360,
    "test": 10_709,
}
REQUIRED_MANIFEST_COLUMNS = {
    "relative_path",
    "split",
    "class_index",
    "class_label",
}

ManifestRecord: TypeAlias = dict[str, str]


class ConfigurationError(ValueError):
    """Raised when classification settings or dataset manifests are invalid."""

    def __init__(self, issues: list[str]) -> None:
        self.issues = issues
        super().__init__("; ".join(issues))


@dataclass(frozen=True)
class TrainingOptions:
    model_name: str = "efficientnet_b0"
    image_size: tuple[int, int] = (224, 224)
    batch_size: int = 8
    optimizer: str = "AdamW"
    learning_rate: float = 0.0001
    weight_decay: float = 0.0001
    epochs: int = 20
    random_seed: int = 42
    mixed_precision: bool | None = None
    device_preference: str = "auto"


@dataclass(frozen=True)
class ClassificationDatasetConfig:
    root: Path
    original_manifest: Path
    prepared_manifest: Path
    class_names: tuple[str, ...]
    split_counts: Mapping[str, int]

    @property
    def num_classes(self) -> int:
        return len(self.class_names)


@dataclass(frozen=True)
class ClassificationTrainingConfig:
    model_name: str
    num_classes: int
    image_size: tuple[int, int]
    batch_size: int
    optimizer: str
    learning_rate: float
    weight_decay: float
    epochs: int
    random_seed: int
    mixed_precision: bool
    device: torch.device
    dataset_root: Path
    manifest_path: Path
    train_split: Literal["train"] = "train"
    validation_split: Literal["validation"] = "validation"


@dataclass(frozen=True)
class ClassificationInferenceConfig:
    model_name: str
    num_classes: int
    image_size: tuple[int, int]
    device: torch.device
    class_names: tuple[str, ...]
    checkpoint_path: Path


@dataclass(frozen=True)
class ClassificationConfig:
    dataset: ClassificationDatasetConfig
    training: ClassificationTrainingConfig
    inference: ClassificationInferenceConfig


def _resolve_ml_path(path: str | Path) -> Path:
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = ML_ROOT / candidate
    return candidate.resolve()


def _validate_training_options(options: TrainingOptions) -> tuple[int, int]:
    if not isinstance(options.model_name, str) or not options.model_name.strip():
        raise ConfigurationError(["model_name must be a non-empty string."])
    if not isinstance(options.optimizer, str) or not options.optimizer.strip():
        raise ConfigurationError(["optimizer must be a non-empty string."])
    if (
        not isinstance(options.image_size, (tuple, list))
        or len(options.image_size) != 2
        or any(
            isinstance(dimension, bool)
            or not isinstance(dimension, int)
            or dimension <= 0
            for dimension in options.image_size
        )
    ):
        raise ConfigurationError(
            ["image_size must contain two positive integer dimensions."]
        )
    if (
        isinstance(options.batch_size, bool)
        or not isinstance(options.batch_size, int)
        or options.batch_size <= 0
    ):
        raise ConfigurationError(["batch_size must be a positive integer."])
    if (
        isinstance(options.epochs, bool)
        or not isinstance(options.epochs, int)
        or options.epochs <= 0
    ):
        raise ConfigurationError(["epochs must be a positive integer."])
    if (
        isinstance(options.random_seed, bool)
        or not isinstance(options.random_seed, int)
        or options.random_seed < 0
    ):
        raise ConfigurationError(["random_seed must be a non-negative integer."])
    if (
        isinstance(options.learning_rate, bool)
        or not isinstance(options.learning_rate, (int, float))
        or not math.isfinite(options.learning_rate)
        or options.learning_rate <= 0
    ):
        raise ConfigurationError(["learning_rate must be a finite positive number."])
    if (
        isinstance(options.weight_decay, bool)
        or not isinstance(options.weight_decay, (int, float))
        or not math.isfinite(options.weight_decay)
        or options.weight_decay < 0
    ):
        raise ConfigurationError(
            ["weight_decay must be a finite non-negative number."]
        )
    if options.mixed_precision is not None and not isinstance(
        options.mixed_precision, bool
    ):
        raise ConfigurationError(["mixed_precision must be true, false, or None."])
    if (
        not isinstance(options.device_preference, str)
        or options.device_preference not in {"auto", "cpu", "cuda"}
    ):
        raise ConfigurationError(
            ["device_preference must be one of: auto, cpu, cuda."]
        )

    return int(options.image_size[0]), int(options.image_size[1])


def _resolve_device(device_preference: str) -> torch.device:
    cuda_available = torch.cuda.is_available()
    if device_preference == "cuda" and not cuda_available:
        raise ConfigurationError(
            ["CUDA was requested, but torch.cuda.is_available() is false."]
        )
    if device_preference == "cpu":
        return torch.device("cpu")
    if device_preference == "cuda" or cuda_available:
        return torch.device("cuda")
    return torch.device("cpu")


def _read_manifest(path: Path) -> tuple[list[str], list[ManifestRecord]]:
    if not path.is_file():
        raise ConfigurationError([f"Required manifest is missing: {path}"])

    with path.open("r", encoding="utf-8-sig", newline="") as manifest_file:
        reader = csv.DictReader(manifest_file)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ConfigurationError([f"Manifest has no header row: {path}"])

        duplicates = sorted(
            name for name, count in Counter(fieldnames).items() if count > 1
        )
        if duplicates:
            raise ConfigurationError(
                [f"Manifest has duplicate columns in {path}: {', '.join(duplicates)}"]
            )

        missing_columns = sorted(REQUIRED_MANIFEST_COLUMNS - set(fieldnames))
        if missing_columns:
            raise ConfigurationError(
                [
                    f"Manifest {path} is missing required columns: "
                    f"{', '.join(missing_columns)}"
                ]
            )

        rows: list[ManifestRecord] = []
        malformed_rows: list[str] = []
        for line_number, row in enumerate(reader, start=2):
            if None in row:
                malformed_rows.append(
                    f"{path}: CSV row {line_number} has extra values."
                )
                continue
            missing_values = [
                column for column in fieldnames if row.get(column) is None
            ]
            if missing_values:
                malformed_rows.append(
                    f"{path}: CSV row {line_number} is missing values for "
                    f"{', '.join(missing_values)}."
                )
                continue
            rows.append({column: row[column] for column in fieldnames})

        if malformed_rows:
            raise ConfigurationError(malformed_rows)

    return fieldnames, rows


def _class_mapping(
    records: list[ManifestRecord],
) -> tuple[tuple[str, ...], dict[str, int]]:
    label_to_index: dict[str, int] = {}
    index_to_label: dict[int, str] = {}
    for row_number, record in enumerate(records, start=2):
        label = record["class_label"].strip()
        try:
            index = int(record["class_index"])
        except ValueError as error:
            raise ConfigurationError(
                [f"CSV row {row_number} has an invalid class_index."]
            ) from error
        if not label:
            raise ConfigurationError([f"CSV row {row_number} has an empty class_label."])
        if label in label_to_index and label_to_index[label] != index:
            raise ConfigurationError(
                [f"Class {label!r} maps to more than one class_index."]
            )
        if index in index_to_label and index_to_label[index] != label:
            raise ConfigurationError(
                [f"class_index {index} maps to more than one class_label."]
            )
        label_to_index[label] = index
        index_to_label[index] = label

    expected_indices = set(range(len(index_to_label)))
    if set(index_to_label) != expected_indices:
        raise ConfigurationError(
            ["class_index values must be contiguous and start at 0."]
        )
    class_names = tuple(index_to_label[index] for index in range(len(index_to_label)))
    return class_names, label_to_index


def _split_path_sets(
    records: list[ManifestRecord],
    allowed_splits: set[str],
    manifest_path: Path,
) -> dict[str, set[str]]:
    paths_by_split = {split: set() for split in allowed_splits}
    seen_paths: set[str] = set()
    issues: list[str] = []

    for row_number, record in enumerate(records, start=2):
        split = record["split"].strip()
        relative_path = record["relative_path"].strip()
        if split not in allowed_splits:
            issues.append(
                f"{manifest_path}: CSV row {row_number} has unsupported split "
                f"{split!r}."
            )
            continue
        if not relative_path or "\\" in relative_path:
            issues.append(
                f"{manifest_path}: CSV row {row_number} has an empty or invalid "
                "relative_path."
            )
            continue

        path = PurePosixPath(relative_path)
        if path.is_absolute() or ".." in path.parts:
            issues.append(
                f"{manifest_path}: CSV row {row_number} has an unsafe path "
                f"{relative_path!r}."
            )
            continue

        path_key = path.as_posix().casefold()
        if path_key in seen_paths:
            issues.append(
                f"{manifest_path}: duplicate image path {relative_path!r}."
            )
        seen_paths.add(path_key)
        paths_by_split[split].add(path_key)

    if issues:
        raise ConfigurationError(issues)
    return paths_by_split


def _records_by_path(
    records: list[ManifestRecord],
    split: str,
    fieldnames: list[str],
) -> dict[str, tuple[str, ...]]:
    return {
        record["relative_path"].casefold(): tuple(record[field] for field in fieldnames)
        for record in records
        if record["split"] == split
    }


def _validate_split_isolation(
    original_records: list[ManifestRecord],
    prepared_records: list[ManifestRecord],
    fieldnames: list[str],
) -> None:
    original_train = {
        record["relative_path"].casefold()
        for record in original_records
        if record["split"] == "train"
    }
    original_test = {
        record["relative_path"].casefold()
        for record in original_records
        if record["split"] == "test"
    }
    prepared_train = {
        record["relative_path"].casefold()
        for record in prepared_records
        if record["split"] == "train"
    }
    prepared_validation = {
        record["relative_path"].casefold()
        for record in prepared_records
        if record["split"] == "validation"
    }
    prepared_test = {
        record["relative_path"].casefold()
        for record in prepared_records
        if record["split"] == "test"
    }

    issues: list[str] = []
    if prepared_train & prepared_validation:
        issues.append("Training and validation contain overlapping image paths.")
    if prepared_test & (prepared_train | prepared_validation):
        issues.append("Official test images occur in training or validation.")
    if prepared_test != original_test:
        issues.append("The prepared test paths differ from the original test paths.")
    if (prepared_train | prepared_validation) != original_train:
        issues.append(
            "Training and validation do not partition the original training paths."
        )

    original_test_records = _records_by_path(original_records, "test", fieldnames)
    prepared_test_records = _records_by_path(prepared_records, "test", fieldnames)
    if original_test_records != prepared_test_records:
        issues.append("Original test records were modified in the prepared manifest.")

    if issues:
        raise ConfigurationError(issues)


def _validate_image_paths(
    dataset_root: Path,
    records: list[ManifestRecord],
) -> None:
    resolved_root = dataset_root.resolve()
    missing: list[str] = []
    unsafe: list[str] = []
    for record in records:
        relative_path = record["relative_path"]
        image_path = dataset_root.joinpath(*PurePosixPath(relative_path).parts).resolve()
        try:
            image_path.relative_to(resolved_root)
        except ValueError:
            unsafe.append(relative_path)
            continue
        if not image_path.is_file():
            missing.append(relative_path)

    issues: list[str] = []
    if unsafe:
        issues.append(
            f"{len(unsafe)} image paths resolve outside the dataset root; "
            f"examples: {', '.join(unsafe[:5])}."
        )
    if missing:
        issues.append(
            f"{len(missing)} image files are unavailable; "
            f"examples: {', '.join(missing[:5])}."
        )
    if issues:
        raise ConfigurationError(issues)


def load_classification_config(
    *,
    training_options: TrainingOptions | None = None,
    dataset_root: str | Path = DATASET_ROOT,
    original_manifest: str | Path | None = None,
    prepared_manifest: str | Path | None = None,
    checkpoint_path: str | Path = DEFAULT_CHECKPOINT_PATH,
) -> ClassificationConfig:
    options = training_options or TrainingOptions()
    image_size = _validate_training_options(options)

    resolved_root = _resolve_ml_path(dataset_root)
    if not resolved_root.is_dir():
        raise ConfigurationError(
            [f"Dataset directory is unavailable: {resolved_root}"]
        )
    original_path = _resolve_ml_path(
        original_manifest
        if original_manifest is not None
        else resolved_root / "manifests" / "dataset_manifest.csv"
    )
    prepared_path = _resolve_ml_path(
        prepared_manifest
        if prepared_manifest is not None
        else resolved_root / "manifests" / "training_manifest.csv"
    )
    resolved_checkpoint = _resolve_ml_path(checkpoint_path)

    original_columns, original_records = _read_manifest(original_path)
    prepared_columns, prepared_records = _read_manifest(prepared_path)
    if original_columns != prepared_columns:
        raise ConfigurationError(
            ["Original and prepared manifests do not have identical columns."]
        )

    original_counts = Counter(record["split"] for record in original_records)
    if original_counts != Counter(EXPECTED_ORIGINAL_SPLIT_COUNTS):
        raise ConfigurationError(
            "Original split counts differ from the verified dataset: "
            f"expected {EXPECTED_ORIGINAL_SPLIT_COUNTS}, found {dict(original_counts)}."
        )
    prepared_counts = Counter(record["split"] for record in prepared_records)
    if prepared_counts != Counter(EXPECTED_PREPARED_SPLIT_COUNTS):
        raise ConfigurationError(
            "Prepared split counts differ from the verified split: "
            f"expected {EXPECTED_PREPARED_SPLIT_COUNTS}, "
            f"found {dict(prepared_counts)}."
        )

    original_classes, original_class_indices = _class_mapping(original_records)
    class_names, class_indices = _class_mapping(prepared_records)
    if original_classes != class_names or original_class_indices != class_indices:
        raise ConfigurationError(
            ["Original and prepared class labels or class indices differ."]
        )
    if len(class_names) != EXPECTED_CLASS_COUNT:
        raise ConfigurationError(
            f"Expected {EXPECTED_CLASS_COUNT} classes; found {len(class_names)}."
        )

    original_paths = _split_path_sets(
        original_records,
        set(EXPECTED_ORIGINAL_SPLIT_COUNTS),
        original_path,
    )
    prepared_paths = _split_path_sets(
        prepared_records,
        set(EXPECTED_PREPARED_SPLIT_COUNTS),
        prepared_path,
    )
    _validate_split_isolation(
        original_records,
        prepared_records,
        prepared_columns,
    )

    expected_classes_by_split = {
        "train": {
            record["class_label"]
            for record in original_records
            if record["split"] == "train"
        },
        "validation": {
            record["class_label"]
            for record in original_records
            if record["split"] == "train"
        },
        "test": {
            record["class_label"]
            for record in original_records
            if record["split"] == "test"
        },
    }
    class_issues = []
    for split, expected_classes in expected_classes_by_split.items():
        actual_classes = {
            record["class_label"]
            for record in prepared_records
            if record["split"] == split
        }
        missing_classes = expected_classes - actual_classes
        if missing_classes:
            class_issues.append(
                f"Split {split!r} is missing supported classes: "
                f"{', '.join(sorted(missing_classes))}."
            )
    if class_issues:
        raise ConfigurationError(class_issues)

    _validate_image_paths(resolved_root, prepared_records)

    device = _resolve_device(options.device_preference)
    mixed_precision = options.mixed_precision
    if mixed_precision is None:
        mixed_precision = device.type == "cuda"
    elif mixed_precision and device.type != "cuda":
        raise ConfigurationError(
            ["mixed_precision requires a CUDA device in this configuration."]
        )

    dataset_config = ClassificationDatasetConfig(
        root=resolved_root,
        original_manifest=original_path,
        prepared_manifest=prepared_path,
        class_names=class_names,
        split_counts=MappingProxyType(dict(prepared_counts)),
    )
    training_config = ClassificationTrainingConfig(
        model_name=options.model_name.strip(),
        num_classes=len(class_names),
        image_size=image_size,
        batch_size=options.batch_size,
        optimizer=options.optimizer.strip(),
        learning_rate=float(options.learning_rate),
        weight_decay=float(options.weight_decay),
        epochs=options.epochs,
        random_seed=options.random_seed,
        mixed_precision=mixed_precision,
        device=device,
        dataset_root=resolved_root,
        manifest_path=prepared_path,
    )
    inference_config = ClassificationInferenceConfig(
        model_name=options.model_name.strip(),
        num_classes=len(class_names),
        image_size=image_size,
        device=device,
        class_names=class_names,
        checkpoint_path=resolved_checkpoint,
    )
    return ClassificationConfig(
        dataset=dataset_config,
        training=training_config,
        inference=inference_config,
    )
