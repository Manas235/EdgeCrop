from pathlib import Path

import pytest
import torch

from ml.configs.classification_config import (
    ConfigurationError,
    TrainingOptions,
    _validate_split_isolation,
    load_classification_config,
)


def test_loads_verified_classification_configuration() -> None:
    config = load_classification_config()

    assert config.dataset.num_classes == 38
    assert config.training.num_classes == 38
    assert config.training.image_size == (224, 224)
    assert config.training.batch_size == 8
    assert config.training.optimizer == "AdamW"
    assert config.training.learning_rate == 0.0001
    assert config.training.weight_decay == 0.0001
    assert config.training.epochs == 20
    assert config.training.random_seed == 42
    assert config.training.train_split == "train"
    assert config.training.validation_split == "validation"
    assert not hasattr(config.training, "test_split")
    assert dict(config.dataset.split_counts) == {
        "train": 39_236,
        "validation": 4_360,
        "test": 10_709,
    }
    assert config.training.device.type == (
        "cuda" if torch.cuda.is_available() else "cpu"
    )
    assert config.training.mixed_precision is torch.cuda.is_available()
    assert config.dataset.root.is_absolute()
    assert config.dataset.original_manifest.is_file()
    assert config.dataset.prepared_manifest.is_file()
    assert config.inference.checkpoint_path == (
        Path(__file__).resolve().parents[1]
        / "checkpoints"
        / "plantvillage"
        / "efficientnet_b0_best.pt"
    )
    assert not config.inference.checkpoint_path.exists()


def test_rejects_invalid_training_options_before_loading_manifests() -> None:
    with pytest.raises(ConfigurationError, match="batch_size"):
        load_classification_config(
            training_options=TrainingOptions(batch_size=0),
        )


def test_rejects_unavailable_dataset_path(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="Dataset directory is unavailable"):
        load_classification_config(dataset_root=tmp_path / "not-created")


def test_official_test_record_cannot_be_assigned_to_training() -> None:
    columns = ["relative_path", "split", "class_label"]
    original = [
        {"relative_path": "train.jpg", "split": "train", "class_label": "crop"},
        {"relative_path": "test.jpg", "split": "test", "class_label": "crop"},
    ]
    prepared = [
        {"relative_path": "train.jpg", "split": "train", "class_label": "crop"},
        {"relative_path": "test.jpg", "split": "train", "class_label": "crop"},
    ]

    with pytest.raises(ConfigurationError, match="test"):
        _validate_split_isolation(original, prepared, columns)
