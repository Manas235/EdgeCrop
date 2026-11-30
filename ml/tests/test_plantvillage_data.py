import hashlib
from pathlib import Path

import pytest
import torch
from PIL import Image
from torch.utils.data import RandomSampler, SequentialSampler
from torchvision import transforms

from ml.configs.classification_config import ClassificationConfig, load_classification_config
from ml.data.plantvillage import (
    ImageReadError,
    _read_rgb_image,
    create_test_dataloader,
    create_training_dataloaders,
)


@pytest.fixture(scope="module")
def classification_config() -> ClassificationConfig:
    return load_classification_config()


@pytest.fixture(scope="module")
def dataloaders(classification_config):
    training = create_training_dataloaders(classification_config)
    test = create_test_dataloader(classification_config)
    return {
        "train": training.train,
        "validation": training.validation,
        "test": test,
    }


def test_datasets_match_manifest_lengths_and_classes(
    classification_config: ClassificationConfig,
    dataloaders,
) -> None:
    expected_labels = set(range(classification_config.dataset.num_classes))

    for split, dataloader in dataloaders.items():
        dataset = dataloader.dataset
        assert len(dataset) == classification_config.dataset.split_counts[split]
        assert set(dataset.labels) == expected_labels
        assert all(path.is_absolute() for path in dataset.image_paths)
        assert all(
            path.is_relative_to(classification_config.dataset.root)
            for path in dataset.image_paths
        )
        assert dataset.class_to_index == {
            class_name: index
            for index, class_name in enumerate(
                classification_config.dataset.class_names
            )
        }


def test_all_splits_return_rgb_image_tensors_and_valid_labels(dataloaders) -> None:
    for dataloader in dataloaders.values():
        images, labels = next(iter(dataloader))
        assert images.shape == (8, 3, 224, 224)
        assert images.dtype == torch.float32
        assert labels.shape == (8,)
        assert labels.dtype == torch.int64
        assert int(labels.min()) >= 0
        assert int(labels.max()) < 38


def test_only_training_dataset_uses_random_augmentation(dataloaders) -> None:
    train_transforms = dataloaders["train"].dataset.transform.transforms
    random_augmentation_types = (
        transforms.RandomHorizontalFlip,
        transforms.RandomRotation,
        transforms.ColorJitter,
    )
    assert all(
        any(isinstance(operation, transform_type) for operation in train_transforms)
        for transform_type in random_augmentation_types
    )

    for split in ("validation", "test"):
        evaluation_transforms = dataloaders[split].dataset.transform.transforms
        assert not any(
            isinstance(operation, random_augmentation_types)
            for operation in evaluation_transforms
        )
        assert isinstance(evaluation_transforms[0], transforms.Resize)
        assert isinstance(evaluation_transforms[-1], transforms.Normalize)


def test_windows_safe_dataloader_settings(dataloaders, classification_config) -> None:
    train_loader = dataloaders["train"]
    validation_loader = dataloaders["validation"]
    test_loader = dataloaders["test"]

    assert train_loader.batch_size == classification_config.training.batch_size == 8
    assert train_loader.num_workers == validation_loader.num_workers == 0
    assert test_loader.num_workers == 0
    assert train_loader.pin_memory is (
        classification_config.training.device.type == "cuda"
    )
    assert isinstance(train_loader.sampler, RandomSampler)
    assert isinstance(validation_loader.sampler, SequentialSampler)
    assert isinstance(test_loader.sampler, SequentialSampler)


def test_image_read_errors_include_path_and_reads_do_not_modify_source_data(
    dataloaders,
    classification_config: ClassificationConfig,
    tmp_path: Path,
) -> None:
    original_manifest = classification_config.dataset.original_manifest
    prepared_manifest = classification_config.dataset.prepared_manifest
    class_mapping = prepared_manifest.parent / "class_mapping.json"
    sample_image = dataloaders["train"].dataset.image_paths[0]
    protected_paths = (
        original_manifest,
        prepared_manifest,
        class_mapping,
        sample_image,
    )
    before_hashes = {
        path: hashlib.sha256(path.read_bytes()).digest() for path in protected_paths
    }

    for dataloader in dataloaders.values():
        dataloader.dataset[0]

    after_hashes = {
        path: hashlib.sha256(path.read_bytes()).digest() for path in protected_paths
    }
    assert before_hashes == after_hashes

    grayscale_image = tmp_path / "grayscale.png"
    Image.new("L", (4, 4), color=128).save(grayscale_image)
    assert _read_rgb_image(grayscale_image, "test").mode == "RGB"

    unreadable_image = tmp_path / "unreadable.png"
    unreadable_image.write_bytes(b"not an image")
    with pytest.raises(ImageReadError) as error:
        _read_rgb_image(unreadable_image, "test")
    assert str(unreadable_image) in str(error.value)

