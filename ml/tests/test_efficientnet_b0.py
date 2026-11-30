from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

import pytest
import torch
from torch import nn
from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0

from ml.configs.classification_config import (
    ClassificationConfig,
    ClassificationDatasetConfig,
    ClassificationInferenceConfig,
    ClassificationTrainingConfig,
)
from ml.models import (
    ModelConfigurationError,
    count_parameters,
    create_efficientnet_b0,
    format_parameter_counts,
    freeze_backbone,
    unfreeze_backbone,
)
import ml.models.efficientnet_b0 as efficientnet_module


def make_config(num_classes: int = 38) -> ClassificationConfig:
    class_names = tuple(f"class_{index}" for index in range(num_classes))
    dataset = ClassificationDatasetConfig(
        root=Path("."),
        original_manifest=Path("original.csv"),
        prepared_manifest=Path("prepared.csv"),
        class_names=class_names,
        split_counts=MappingProxyType(
            {"train": 1, "validation": 1, "test": 1}
        ),
    )
    training = ClassificationTrainingConfig(
        model_name="efficientnet_b0",
        num_classes=num_classes,
        image_size=(224, 224),
        batch_size=8,
        optimizer="AdamW",
        learning_rate=0.0001,
        weight_decay=0.0001,
        epochs=20,
        random_seed=42,
        mixed_precision=False,
        device=torch.device("cpu"),
        dataset_root=Path("."),
        manifest_path=Path("prepared.csv"),
    )
    inference = ClassificationInferenceConfig(
        model_name="efficientnet_b0",
        num_classes=num_classes,
        image_size=(224, 224),
        device=torch.device("cpu"),
        class_names=class_names,
        checkpoint_path=Path("model.pt"),
    )
    return ClassificationConfig(
        dataset=dataset,
        training=training,
        inference=inference,
    )


def test_factory_builds_dynamic_classifier_and_cpu_logits() -> None:
    model = create_efficientnet_b0(make_config(), pretrained=False, device="cpu")
    model.eval()

    assert isinstance(model.classifier[-1], nn.Linear)
    assert model.classifier[-1].out_features == 38
    with torch.inference_mode():
        logits = model(torch.zeros(1, 3, 224, 224))
    assert logits.shape == (1, 38)


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_cuda_forward_pass() -> None:
    model = create_efficientnet_b0(make_config(), pretrained=False, device="cuda")
    model.eval()
    with torch.inference_mode():
        logits = model(torch.zeros(1, 3, 224, 224, device="cuda"))
    assert logits.device.type == "cuda"
    assert logits.shape == (1, 38)


def test_backbone_freeze_and_unfreeze_leave_classifier_trainable() -> None:
    model = create_efficientnet_b0(
        make_config(),
        pretrained=False,
        freeze_backbone=True,
    )
    assert all(not parameter.requires_grad for parameter in model.features.parameters())
    assert all(parameter.requires_grad for parameter in model.classifier.parameters())

    unfreeze_backbone(model)
    assert all(parameter.requires_grad for parameter in model.features.parameters())

    freeze_backbone(model)
    assert all(not parameter.requires_grad for parameter in model.features.parameters())


def test_parameter_counts_report_total_trainable_and_frozen_parameters() -> None:
    model = create_efficientnet_b0(make_config(), pretrained=False, device="cpu")
    counts = count_parameters(model)

    assert counts.total > 0
    assert counts.trainable == counts.total
    assert counts.frozen == 0
    assert "trainable" in format_parameter_counts(model)

    freeze_backbone(model)
    frozen_counts = count_parameters(model)
    assert frozen_counts.total == counts.total
    assert frozen_counts.trainable < counts.trainable
    assert frozen_counts.frozen == counts.total - frozen_counts.trainable


def test_pretrained_path_uses_torchvision_weights_api_without_downloading(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested_weights = []

    def build_without_download(*, weights):
        requested_weights.append(weights)
        return efficientnet_b0(weights=None)

    monkeypatch.setattr(efficientnet_module, "efficientnet_b0", build_without_download)
    create_efficientnet_b0(make_config(), pretrained=True, device="cpu")

    assert requested_weights == [EfficientNet_B0_Weights.DEFAULT]


def test_factory_rejects_invalid_or_inconsistent_class_counts() -> None:
    with pytest.raises(ModelConfigurationError, match="at least 2"):
        create_efficientnet_b0(make_config(num_classes=1), pretrained=False)

    config = make_config()
    invalid_training = replace(config.training, num_classes=37)
    with pytest.raises(ModelConfigurationError, match="must match"):
        create_efficientnet_b0(
            replace(config, training=invalid_training),
            pretrained=False,
        )
