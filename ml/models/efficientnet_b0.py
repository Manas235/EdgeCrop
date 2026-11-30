from dataclasses import dataclass

import torch
from torch import nn
from torchvision.models import EfficientNet_B0_Weights, efficientnet_b0
from torchvision.models.efficientnet import EfficientNet

from ml.configs.classification_config import ClassificationConfig


class ModelConfigurationError(ValueError):
    """Raised when a classification config cannot build the requested model."""


@dataclass(frozen=True)
class ModelParameterCounts:
    total: int
    trainable: int
    frozen: int


def _validate_config(config: ClassificationConfig) -> int:
    if not isinstance(config.training.model_name, str) or not isinstance(
        config.inference.model_name, str
    ):
        raise ModelConfigurationError("Configured model names must be strings.")

    model_name = config.training.model_name.casefold().replace("-", "_")
    if model_name != "efficientnet_b0":
        raise ModelConfigurationError(
            "This model factory only supports the 'efficientnet_b0' architecture; "
            f"received {config.training.model_name!r}."
        )
    inference_model_name = (
        config.inference.model_name.casefold().replace("-", "_")
    )
    if inference_model_name != model_name:
        raise ModelConfigurationError(
            "Training and inference model names must match."
        )

    num_classes = config.training.num_classes
    if isinstance(num_classes, bool) or not isinstance(num_classes, int) or num_classes < 2:
        raise ModelConfigurationError(
            f"num_classes must be an integer of at least 2; received {num_classes!r}."
        )
    if (
        config.dataset.num_classes != num_classes
        or config.inference.num_classes != num_classes
    ):
        raise ModelConfigurationError(
            "Training, dataset, and inference class counts must match."
        )
    return num_classes


def _resolve_device(
    config: ClassificationConfig,
    device: torch.device | str | None,
) -> torch.device:
    try:
        target = torch.device(device if device is not None else config.training.device)
    except (TypeError, RuntimeError) as error:
        raise ModelConfigurationError(f"Invalid model device: {device!r}.") from error

    if target.type == "cuda":
        if not torch.cuda.is_available():
            raise ModelConfigurationError(
                "A CUDA device was requested, but CUDA is unavailable."
            )
        if target.index is not None and target.index >= torch.cuda.device_count():
            raise ModelConfigurationError(
                f"CUDA device index {target.index} is unavailable."
            )
    return target


def create_efficientnet_b0(
    config: ClassificationConfig,
    *,
    pretrained: bool = True,
    freeze_backbone: bool = False,
    device: torch.device | str | None = None,
) -> EfficientNet:
    """Build EfficientNet-B0 with a fresh head sized from the classification config."""
    if not isinstance(pretrained, bool):
        raise ModelConfigurationError("pretrained must be a boolean.")
    if not isinstance(freeze_backbone, bool):
        raise ModelConfigurationError("freeze_backbone must be a boolean.")

    num_classes = _validate_config(config)
    target_device = _resolve_device(config, device)
    weights = EfficientNet_B0_Weights.DEFAULT if pretrained else None
    model = efficientnet_b0(weights=weights)

    classifier = model.classifier
    if not isinstance(classifier, nn.Sequential) or not isinstance(
        classifier[-1], nn.Linear
    ):
        raise ModelConfigurationError(
            "TorchVision EfficientNet-B0 has an unexpected classifier layout."
        )

    classifier[-1] = nn.Linear(classifier[-1].in_features, num_classes)
    if freeze_backbone:
        set_backbone_trainable(model, trainable=False)
    return model.to(target_device)


def set_backbone_trainable(model: nn.Module, *, trainable: bool) -> None:
    if not isinstance(trainable, bool):
        raise ValueError("trainable must be a boolean.")
    backbone = getattr(model, "features", None)
    if not isinstance(backbone, nn.Module):
        raise TypeError("Expected a TorchVision EfficientNet model with .features.")
    for parameter in backbone.parameters():
        parameter.requires_grad = trainable


def freeze_backbone(model: nn.Module) -> None:
    set_backbone_trainable(model, trainable=False)


def unfreeze_backbone(model: nn.Module) -> None:
    set_backbone_trainable(model, trainable=True)


def count_parameters(model: nn.Module) -> ModelParameterCounts:
    parameters = tuple(model.parameters())
    total = sum(parameter.numel() for parameter in parameters)
    trainable = sum(
        parameter.numel() for parameter in parameters if parameter.requires_grad
    )
    return ModelParameterCounts(
        total=total,
        trainable=trainable,
        frozen=total - trainable,
    )


def format_parameter_counts(model: nn.Module) -> str:
    counts = count_parameters(model)
    return (
        f"Parameters: {counts.total:,} total, "
        f"{counts.trainable:,} trainable, {counts.frozen:,} frozen."
    )
