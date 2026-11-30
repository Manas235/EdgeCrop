from __future__ import annotations

import csv
import math
import os
import pickle
import random
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import numpy as np
import torch
from torch import Tensor, nn
from torch.optim import AdamW, Optimizer
from torch.optim.lr_scheduler import ReduceLROnPlateau
from torch.utils.data import DataLoader

from ml.configs.classification_config import (
    ML_ROOT,
    ClassificationConfig,
)
from ml.data import (
    TrainingDataLoaders,
    create_training_dataloaders,
    load_class_to_index,
)
from ml.models import create_efficientnet_b0


CHECKPOINT_FORMAT_VERSION = 1
HISTORY_FIELDS = (
    "epoch",
    "training_loss",
    "training_accuracy",
    "validation_loss",
    "validation_accuracy",
    "learning_rate",
    "next_learning_rate",
    "epoch_seconds",
    "peak_gpu_memory_mb",
    "peak_gpu_reserved_mb",
)


class TrainingPipelineError(RuntimeError):
    """Raised when a training run cannot safely continue."""


class TrainingOutOfMemoryError(TrainingPipelineError):
    """Raised when CUDA runs out of memory without changing run settings."""


@dataclass(frozen=True)
class EpochMetrics:
    loss: float
    accuracy: float
    samples: int


@dataclass(frozen=True)
class TrainingRunOptions:
    patience: int = 5
    min_delta: float = 0.0
    scheduler_patience: int = 2
    scheduler_factor: float = 0.5
    minimum_learning_rate: float = 1e-7
    num_workers: int = 0
    pretrained: bool = True
    freeze_backbone: bool = False
    restore_best: bool = True


@dataclass(frozen=True)
class TrainingResult:
    model: nn.Module
    history: tuple[dict[str, int | float | None], ...]
    best_checkpoint: Path
    latest_checkpoint: Path
    history_csv: Path
    loss_plot: Path
    accuracy_plot: Path
    best_validation_loss: float
    best_validation_accuracy: float
    stopped_early: bool


class EarlyStopping:
    def __init__(self, *, patience: int, min_delta: float = 0.0) -> None:
        if isinstance(patience, bool) or not isinstance(patience, int) or patience < 1:
            raise ValueError("patience must be a positive integer.")
        if (
            isinstance(min_delta, bool)
            or not isinstance(min_delta, (int, float))
            or not math.isfinite(min_delta)
            or min_delta < 0
        ):
            raise ValueError("min_delta must be a finite non-negative number.")
        self.patience = patience
        self.min_delta = float(min_delta)
        self.best_loss = math.inf
        self.best_significant_loss = math.inf
        self.bad_epochs = 0

    def update(self, validation_loss: float) -> bool:
        if not math.isfinite(validation_loss):
            raise TrainingPipelineError(
                f"Validation loss must be finite; received {validation_loss!r}."
            )
        improved = validation_loss < self.best_loss
        if improved:
            self.best_loss = float(validation_loss)
        if self.best_significant_loss - validation_loss > self.min_delta:
            self.best_significant_loss = float(validation_loss)
            self.bad_epochs = 0
        else:
            self.bad_epochs += 1
        return improved

    @property
    def should_stop(self) -> bool:
        return self.bad_epochs >= self.patience

    def state_dict(self) -> dict[str, int | float]:
        return {
            "patience": self.patience,
            "min_delta": self.min_delta,
            "best_loss": self.best_loss,
            "best_significant_loss": self.best_significant_loss,
            "bad_epochs": self.bad_epochs,
        }

    def load_state_dict(self, state: Mapping[str, Any]) -> None:
        if (
            state.get("patience") != self.patience
            or float(state.get("min_delta", -1.0)) != self.min_delta
        ):
            raise TrainingPipelineError(
                "Checkpoint early-stopping settings do not match this run."
            )
        best_loss = float(state.get("best_loss", math.inf))
        best_significant_loss = float(
            state.get("best_significant_loss", best_loss)
        )
        bad_epochs = state.get("bad_epochs")
        if not math.isfinite(best_loss) or not math.isfinite(best_significant_loss):
            raise TrainingPipelineError(
                "Checkpoint contains an invalid early-stopping loss."
            )
        if isinstance(bad_epochs, bool) or not isinstance(bad_epochs, int) or bad_epochs < 0:
            raise TrainingPipelineError(
                "Checkpoint contains an invalid early-stopping epoch count."
            )
        self.best_loss = best_loss
        self.best_significant_loss = best_significant_loss
        self.bad_epochs = bad_epochs


def create_lr_scheduler(
    optimizer: Optimizer,
    *,
    patience: int = 2,
    factor: float = 0.5,
    minimum_learning_rate: float = 1e-7,
) -> ReduceLROnPlateau:
    if isinstance(patience, bool) or not isinstance(patience, int) or patience < 0:
        raise ValueError("scheduler patience must be a non-negative integer.")
    if (
        isinstance(factor, bool)
        or not isinstance(factor, (int, float))
        or not math.isfinite(factor)
        or not 0 < factor < 1
    ):
        raise ValueError("scheduler factor must be between 0 and 1.")
    if (
        isinstance(minimum_learning_rate, bool)
        or not isinstance(minimum_learning_rate, (int, float))
        or not math.isfinite(minimum_learning_rate)
        or minimum_learning_rate < 0
    ):
        raise ValueError("minimum_learning_rate must be finite and non-negative.")
    return ReduceLROnPlateau(
        optimizer,
        mode="min",
        factor=float(factor),
        patience=patience,
        min_lr=float(minimum_learning_rate),
    )


def set_reproducibility(seed: int) -> None:
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer.")
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)


def train_one_epoch(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    optimizer: Optimizer,
    device: torch.device | str,
    *,
    mixed_precision: bool = False,
    scaler: torch.amp.GradScaler | None = None,
) -> EpochMetrics:
    target_device = torch.device(device)
    use_amp = mixed_precision and target_device.type == "cuda"
    if use_amp and scaler is None:
        raise TrainingPipelineError(
            "CUDA mixed precision requires a GradScaler."
        )

    model.train()
    loss_total = 0.0
    correct_total = 0
    sample_total = 0
    for images, labels in dataloader:
        images = images.to(
            target_device,
            non_blocking=target_device.type == "cuda",
        )
        labels = labels.to(
            target_device,
            dtype=torch.long,
            non_blocking=target_device.type == "cuda",
        )
        optimizer.zero_grad(set_to_none=True)

        with _autocast_context(use_amp):
            logits = model(images)
            loss = criterion(logits, labels)
        if not torch.isfinite(loss).item():
            raise TrainingPipelineError(
                "Training produced a non-finite loss; stopping the run."
            )

        if use_amp:
            assert scaler is not None
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
        else:
            loss.backward()
            optimizer.step()

        batch_size = labels.size(0)
        loss_total += float(loss.detach().item()) * batch_size
        correct_total += int(logits.detach().argmax(dim=1).eq(labels).sum().item())
        sample_total += batch_size

    return _finish_metrics(loss_total, correct_total, sample_total, "training")


def validate_one_epoch(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    device: torch.device | str,
    *,
    mixed_precision: bool = False,
) -> EpochMetrics:
    target_device = torch.device(device)
    use_amp = mixed_precision and target_device.type == "cuda"
    model.eval()
    loss_total = 0.0
    correct_total = 0
    sample_total = 0
    with torch.inference_mode():
        for images, labels in dataloader:
            images = images.to(
                target_device,
                non_blocking=target_device.type == "cuda",
            )
            labels = labels.to(
                target_device,
                dtype=torch.long,
                non_blocking=target_device.type == "cuda",
            )
            with _autocast_context(use_amp):
                logits = model(images)
                loss = criterion(logits, labels)
            if not torch.isfinite(loss).item():
                raise TrainingPipelineError(
                    "Validation produced a non-finite loss; stopping the run."
                )
            batch_size = labels.size(0)
            loss_total += float(loss.item()) * batch_size
            correct_total += int(logits.argmax(dim=1).eq(labels).sum().item())
            sample_total += batch_size

    return _finish_metrics(loss_total, correct_total, sample_total, "validation")


def train_model(
    config: ClassificationConfig,
    *,
    run_options: TrainingRunOptions | None = None,
    checkpoint_path: str | Path | None = None,
    resume_from: str | Path | None = None,
    model: nn.Module | None = None,
    dataloaders: TrainingDataLoaders | None = None,
) -> TrainingResult:
    options = run_options or TrainingRunOptions()
    _validate_run_options(options)
    if config.training.optimizer.casefold() != "adamw":
        raise TrainingPipelineError(
            "The classification training pipeline currently requires AdamW; "
            f"received {config.training.optimizer!r}."
        )
    device = torch.device(config.training.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise TrainingPipelineError(
            "CUDA is configured but unavailable in this Python process."
        )
    if config.training.mixed_precision and device.type != "cuda":
        raise TrainingPipelineError(
            "Mixed precision is enabled for a non-CUDA device."
        )

    class_to_index = dict(load_class_to_index(config))
    signature = _training_signature(config, options, class_to_index)
    artifacts = _artifact_paths(
        _resolve_ml_path(checkpoint_path or config.inference.checkpoint_path)
    )
    resume_path = _resolve_ml_path(resume_from) if resume_from is not None else None
    resume_payload = _prepare_resume(
        resume_path,
        artifacts,
        signature,
    )
    if resume_payload is None:
        _refuse_existing_artifacts(artifacts)

    set_reproducibility(config.training.random_seed)
    if model is None:
        try:
            model = create_efficientnet_b0(
                config,
                pretrained=options.pretrained and resume_payload is None,
                freeze_backbone=options.freeze_backbone,
                device=device,
            )
        except torch.cuda.OutOfMemoryError as error:
            raise _out_of_memory_error(error, config, epoch=None) from error
    else:
        try:
            model = model.to(device)
        except torch.cuda.OutOfMemoryError as error:
            raise _out_of_memory_error(error, config, epoch=None) from error

    if dataloaders is None:
        dataloaders = create_training_dataloaders(
            config,
            num_workers=options.num_workers,
        )
    _validate_training_loaders(dataloaders)

    trainable_parameters = [
        parameter for parameter in model.parameters() if parameter.requires_grad
    ]
    if not trainable_parameters:
        raise TrainingPipelineError("The model has no trainable parameters.")

    optimizer = AdamW(
        trainable_parameters,
        lr=config.training.learning_rate,
        weight_decay=config.training.weight_decay,
    )
    scheduler = create_lr_scheduler(
        optimizer,
        patience=options.scheduler_patience,
        factor=options.scheduler_factor,
        minimum_learning_rate=options.minimum_learning_rate,
    )
    use_amp = config.training.mixed_precision and device.type == "cuda"
    scaler = torch.amp.GradScaler(device=device.type, enabled=use_amp)
    criterion = nn.CrossEntropyLoss()
    early_stopping = EarlyStopping(
        patience=options.patience,
        min_delta=options.min_delta,
    )
    history: list[dict[str, int | float | None]] = []
    start_epoch = 1
    best_validation_accuracy = 0.0
    run_id = uuid.uuid4().hex

    if resume_payload is not None:
        try:
            _restore_checkpoint(
                resume_payload,
                model=model,
                optimizer=optimizer,
                scheduler=scheduler,
                scaler=scaler,
                early_stopping=early_stopping,
                train_loader=dataloaders.train,
                device=device,
            )
        except torch.cuda.OutOfMemoryError as error:
            raise _out_of_memory_error(error, config, epoch=None) from error
        start_epoch = int(resume_payload["epoch"]) + 1
        best_validation_accuracy = float(
            resume_payload["best_validation_accuracy"]
        )
        history = list(resume_payload["history"])
        run_id = str(resume_payload["run_id"])

    best_validation_loss = early_stopping.best_loss
    stopped_early = False
    if start_epoch <= config.training.epochs:
        artifacts["best_checkpoint"].parent.mkdir(parents=True, exist_ok=True)

    for epoch in range(start_epoch, config.training.epochs + 1):
        started = time.perf_counter()
        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats(device)
        try:
            training_metrics = train_one_epoch(
                model,
                dataloaders.train,
                criterion,
                optimizer,
                device,
                mixed_precision=use_amp,
                scaler=scaler,
            )
            validation_metrics = validate_one_epoch(
                model,
                dataloaders.validation,
                criterion,
                device,
                mixed_precision=use_amp,
            )
        except torch.cuda.OutOfMemoryError as error:
            raise _out_of_memory_error(error, config, epoch=epoch) from error

        epoch_seconds = time.perf_counter() - started
        learning_rate = float(optimizer.param_groups[0]["lr"])
        scheduler.step(validation_metrics.loss)
        next_learning_rate = float(optimizer.param_groups[0]["lr"])
        peak_memory_mb, peak_reserved_mb = _peak_gpu_memory(device)
        improved = early_stopping.update(validation_metrics.loss)
        best_validation_loss = early_stopping.best_loss
        if improved:
            best_validation_accuracy = validation_metrics.accuracy

        record: dict[str, int | float | None] = {
            "epoch": epoch,
            "training_loss": training_metrics.loss,
            "training_accuracy": training_metrics.accuracy,
            "validation_loss": validation_metrics.loss,
            "validation_accuracy": validation_metrics.accuracy,
            "learning_rate": learning_rate,
            "next_learning_rate": next_learning_rate,
            "epoch_seconds": epoch_seconds,
            "peak_gpu_memory_mb": peak_memory_mb,
            "peak_gpu_reserved_mb": peak_reserved_mb,
        }
        history.append(record)

        checkpoint = _checkpoint_payload(
            model=model,
            optimizer=optimizer,
            scheduler=scheduler,
            scaler=scaler,
            epoch=epoch,
            best_validation_loss=best_validation_loss,
            best_validation_accuracy=best_validation_accuracy,
            class_to_index=class_to_index,
            signature=signature,
            early_stopping=early_stopping,
            history=history,
            artifacts=artifacts,
            run_id=run_id,
            train_loader=dataloaders.train,
        )
        if improved:
            _atomic_torch_save(checkpoint, artifacts["best_checkpoint"])
        _atomic_torch_save(checkpoint, artifacts["latest_checkpoint"])
        _write_history(history, artifacts["history_csv"])
        _write_metric_plots(
            history,
            artifacts["loss_plot"],
            artifacts["accuracy_plot"],
        )

        print(
            f"Epoch {epoch}/{config.training.epochs}: "
            f"train loss={training_metrics.loss:.4f}, "
            f"train accuracy={training_metrics.accuracy:.4f}, "
            f"validation loss={validation_metrics.loss:.4f}, "
            f"validation accuracy={validation_metrics.accuracy:.4f}, "
            f"lr={learning_rate:.3g}, "
            f"duration={epoch_seconds:.1f}s"
            + (
                f", peak GPU memory={peak_memory_mb:.0f} MB"
                if peak_memory_mb is not None
                else ""
            )
        )
        if next_learning_rate < learning_rate:
            print(
                f"Validation loss plateaued; learning rate reduced to "
                f"{next_learning_rate:.3g}."
            )
        if early_stopping.should_stop:
            stopped_early = True
            print(
                f"Early stopping after epoch {epoch}; best validation loss "
                f"{best_validation_loss:.4f}."
            )
            break

    if options.restore_best:
        try:
            best_checkpoint = _safe_load_checkpoint(artifacts["best_checkpoint"])
            model.load_state_dict(best_checkpoint["model_state_dict"], strict=True)
        except torch.cuda.OutOfMemoryError as error:
            raise _out_of_memory_error(error, config, epoch=None) from error

    return TrainingResult(
        model=model,
        history=tuple(history),
        best_checkpoint=artifacts["best_checkpoint"],
        latest_checkpoint=artifacts["latest_checkpoint"],
        history_csv=artifacts["history_csv"],
        loss_plot=artifacts["loss_plot"],
        accuracy_plot=artifacts["accuracy_plot"],
        best_validation_loss=best_validation_loss,
        best_validation_accuracy=best_validation_accuracy,
        stopped_early=stopped_early,
    )


def _autocast_context(enabled: bool):
    if enabled:
        return torch.autocast(device_type="cuda", dtype=torch.float16)
    from contextlib import nullcontext

    return nullcontext()


def _finish_metrics(
    loss_total: float,
    correct_total: int,
    sample_total: int,
    split_name: str,
) -> EpochMetrics:
    if sample_total == 0:
        raise TrainingPipelineError(f"The {split_name} DataLoader produced no samples.")
    return EpochMetrics(
        loss=loss_total / sample_total,
        accuracy=correct_total / sample_total,
        samples=sample_total,
    )


def _validate_run_options(options: TrainingRunOptions) -> None:
    if (
        isinstance(options.patience, bool)
        or not isinstance(options.patience, int)
        or options.patience < 1
    ):
        raise ValueError("early-stopping patience must be a positive integer.")
    if (
        isinstance(options.min_delta, bool)
        or not isinstance(options.min_delta, (int, float))
        or not math.isfinite(options.min_delta)
        or options.min_delta < 0
    ):
        raise ValueError("min_delta must be finite and non-negative.")
    if (
        isinstance(options.scheduler_patience, bool)
        or not isinstance(options.scheduler_patience, int)
        or options.scheduler_patience < 0
    ):
        raise ValueError("scheduler_patience must be a non-negative integer.")
    if (
        isinstance(options.num_workers, bool)
        or not isinstance(options.num_workers, int)
        or options.num_workers < 0
    ):
        raise ValueError("num_workers must be a non-negative integer.")
    if (
        isinstance(options.scheduler_factor, bool)
        or not isinstance(options.scheduler_factor, (int, float))
        or not math.isfinite(options.scheduler_factor)
        or not 0 < options.scheduler_factor < 1
    ):
        raise ValueError("scheduler_factor must be between 0 and 1.")
    if (
        isinstance(options.minimum_learning_rate, bool)
        or not isinstance(options.minimum_learning_rate, (int, float))
        or not math.isfinite(options.minimum_learning_rate)
        or options.minimum_learning_rate < 0
    ):
        raise ValueError(
            "minimum_learning_rate must be finite and non-negative."
        )
    if not isinstance(options.pretrained, bool):
        raise ValueError("pretrained must be a boolean.")
    if not isinstance(options.freeze_backbone, bool):
        raise ValueError("freeze_backbone must be a boolean.")
    if not isinstance(options.restore_best, bool):
        raise ValueError("restore_best must be a boolean.")


def _validate_training_loaders(dataloaders: TrainingDataLoaders) -> None:
    if not hasattr(dataloaders, "train") or not hasattr(dataloaders, "validation"):
        raise TrainingPipelineError(
            "Training requires only a TrainingDataLoaders object containing "
            "train and validation loaders; do not pass the official test loader."
        )
    for name, loader, expected_split in (
        ("training", dataloaders.train, "train"),
        ("validation", dataloaders.validation, "validation"),
    ):
        dataset = getattr(loader, "dataset", None)
        actual_split = getattr(dataset, "split", None)
        if actual_split is not None and actual_split != expected_split:
            raise TrainingPipelineError(
                f"The {name} loader contains the {actual_split!r} split; "
                f"expected {expected_split!r}. The official test split is "
                "never used for training or model selection."
            )
        try:
            if len(loader) == 0:
                raise TrainingPipelineError(f"The {name} DataLoader is empty.")
        except TypeError as error:
            raise TrainingPipelineError(
                f"The {name} loader must have a finite length."
            ) from error


def _training_signature(
    config: ClassificationConfig,
    options: TrainingRunOptions,
    class_to_index: Mapping[str, int],
) -> dict[str, Any]:
    training = config.training
    return {
        "model_name": training.model_name,
        "num_classes": training.num_classes,
        "class_names": list(config.dataset.class_names),
        "class_to_index": dict(class_to_index),
        "image_size": list(training.image_size),
        "batch_size": training.batch_size,
        "optimizer": training.optimizer,
        "learning_rate": training.learning_rate,
        "weight_decay": training.weight_decay,
        "random_seed": training.random_seed,
        "mixed_precision": training.mixed_precision,
        "device": str(training.device),
        "run_options": {
            "patience": options.patience,
            "min_delta": float(options.min_delta),
            "scheduler_patience": options.scheduler_patience,
            "scheduler_factor": float(options.scheduler_factor),
            "minimum_learning_rate": float(options.minimum_learning_rate),
            "num_workers": options.num_workers,
            "pretrained": options.pretrained,
            "freeze_backbone": options.freeze_backbone,
        },
    }


def _resolve_ml_path(path: str | Path) -> Path:
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        candidate = ML_ROOT / candidate
    return candidate.resolve()


def _artifact_paths(best_checkpoint: Path) -> dict[str, Path]:
    if best_checkpoint.suffix.lower() not in {".pt", ".pth"}:
        raise ValueError("checkpoint_path must end in .pt or .pth.")
    latest_checkpoint = best_checkpoint.with_name(
        f"{best_checkpoint.stem}.latest{best_checkpoint.suffix}"
    )
    return {
        "best_checkpoint": best_checkpoint,
        "latest_checkpoint": latest_checkpoint,
        "history_csv": best_checkpoint.with_name(
            f"{best_checkpoint.stem}.history.csv"
        ),
        "loss_plot": best_checkpoint.with_name(
            f"{best_checkpoint.stem}.loss.png"
        ),
        "accuracy_plot": best_checkpoint.with_name(
            f"{best_checkpoint.stem}.accuracy.png"
        ),
    }


def _prepare_resume(
    resume_path: Path | None,
    artifacts: Mapping[str, Path],
    signature: Mapping[str, Any],
) -> dict[str, Any] | None:
    if resume_path is None:
        return None
    if not resume_path.is_file():
        raise FileNotFoundError(f"Resume checkpoint does not exist: {resume_path}")
    payload = _safe_load_checkpoint(resume_path)
    if payload.get("format_version") != CHECKPOINT_FORMAT_VERSION:
        raise TrainingPipelineError(
            "The resume checkpoint uses an unsupported format version."
        )
    if payload.get("training_signature") != dict(signature):
        raise TrainingPipelineError(
            "The resume checkpoint is incompatible with the current model, "
            "class mapping, device, optimizer, or training settings."
        )
    expected_artifacts = {key: str(path) for key, path in artifacts.items()}
    if payload.get("artifact_paths") != expected_artifacts:
        raise TrainingPipelineError(
            "The resume checkpoint belongs to a different checkpoint/output path. "
            "Use the same --checkpoint-path as the original run."
        )
    if resume_path not in {
        artifacts["best_checkpoint"],
        artifacts["latest_checkpoint"],
    }:
        raise TrainingPipelineError(
            "Resume only from this run's best or latest checkpoint."
        )
    for checkpoint_key in ("best_checkpoint", "latest_checkpoint"):
        sibling = artifacts[checkpoint_key]
        if sibling.is_file() and sibling != resume_path:
            sibling_payload = _safe_load_checkpoint(sibling)
            if sibling_payload.get("run_id") != payload.get("run_id"):
                raise TrainingPipelineError(
                    f"Refusing to overwrite unrelated checkpoint: {sibling}"
                )
    return payload


def _refuse_existing_artifacts(artifacts: Mapping[str, Path]) -> None:
    existing = [str(path) for path in artifacts.values() if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing training artifacts. Choose a new "
            "checkpoint path or resume the matching run: " + ", ".join(existing)
        )


def _checkpoint_payload(
    *,
    model: nn.Module,
    optimizer: Optimizer,
    scheduler: ReduceLROnPlateau,
    scaler: torch.amp.GradScaler,
    epoch: int,
    best_validation_loss: float,
    best_validation_accuracy: float,
    class_to_index: Mapping[str, int],
    signature: Mapping[str, Any],
    early_stopping: EarlyStopping,
    history: list[dict[str, int | float | None]],
    artifacts: Mapping[str, Path],
    run_id: str,
    train_loader: DataLoader,
) -> dict[str, Any]:
    return {
        "format_version": CHECKPOINT_FORMAT_VERSION,
        "run_id": run_id,
        "epoch": epoch,
        "model_state_dict": _to_cpu(model.state_dict()),
        "optimizer_state_dict": _to_cpu(optimizer.state_dict()),
        "scheduler_state_dict": scheduler.state_dict(),
        "scaler_state_dict": scaler.state_dict(),
        "best_validation_loss": best_validation_loss,
        "best_validation_accuracy": best_validation_accuracy,
        "best_validation_metric": {
            "name": "validation_loss",
            "value": best_validation_loss,
        },
        "class_to_index": dict(class_to_index),
        "model_config": {
            "model_name": signature["model_name"],
            "num_classes": signature["num_classes"],
            "image_size": signature["image_size"],
        },
        "training_signature": dict(signature),
        "early_stopping": early_stopping.state_dict(),
        "history": list(history),
        "artifact_paths": {key: str(path) for key, path in artifacts.items()},
        "rng_state": _capture_rng_state(train_loader),
    }


def _restore_checkpoint(
    payload: Mapping[str, Any],
    *,
    model: nn.Module,
    optimizer: Optimizer,
    scheduler: ReduceLROnPlateau,
    scaler: torch.amp.GradScaler,
    early_stopping: EarlyStopping,
    train_loader: DataLoader,
    device: torch.device,
) -> None:
    required_keys = {
        "model_state_dict",
        "optimizer_state_dict",
        "scheduler_state_dict",
        "scaler_state_dict",
        "early_stopping",
        "history",
        "epoch",
        "best_validation_accuracy",
        "rng_state",
    }
    missing = required_keys - set(payload)
    if missing:
        raise TrainingPipelineError(
            "Resume checkpoint is missing required fields: "
            + ", ".join(sorted(missing))
        )
    try:
        model.load_state_dict(payload["model_state_dict"], strict=True)
        optimizer.load_state_dict(payload["optimizer_state_dict"])
        scheduler.load_state_dict(payload["scheduler_state_dict"])
        scaler.load_state_dict(payload["scaler_state_dict"])
        early_stopping.load_state_dict(payload["early_stopping"])
    except torch.cuda.OutOfMemoryError:
        raise
    except (KeyError, RuntimeError, TypeError, ValueError) as error:
        raise TrainingPipelineError(
            f"Could not restore compatible checkpoint state: {error}"
        ) from error
    _restore_rng_state(payload["rng_state"], train_loader, device)


def _safe_load_checkpoint(path: Path) -> dict[str, Any]:
    try:
        payload = torch.load(path, map_location="cpu", weights_only=True)
    except (OSError, RuntimeError, ValueError, pickle.UnpicklingError) as error:
        raise TrainingPipelineError(
            f"Could not safely load checkpoint {path}: {error}"
        ) from error
    if not isinstance(payload, dict):
        raise TrainingPipelineError(
            f"Checkpoint must contain a dictionary: {path}"
        )
    return payload


def _atomic_torch_save(payload: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
        torch.save(dict(payload), temporary_path)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _to_cpu(value: Any) -> Any:
    if isinstance(value, Tensor):
        return value.detach().cpu().clone()
    if isinstance(value, dict):
        return {key: _to_cpu(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_cpu(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_to_cpu(item) for item in value)
    return value


def _capture_rng_state(train_loader: DataLoader) -> dict[str, Any]:
    numpy_state = np.random.get_state()
    loader_generator = getattr(train_loader, "generator", None)
    return {
        "python": random.getstate(),
        "numpy": {
            "algorithm": numpy_state[0],
            "keys": numpy_state[1].tolist(),
            "position": int(numpy_state[2]),
            "has_gaussian": int(numpy_state[3]),
            "cached_gaussian": float(numpy_state[4]),
        },
        "torch": torch.get_rng_state().cpu(),
        "cuda": (
            [state.cpu() for state in torch.cuda.get_rng_state_all()]
            if torch.cuda.is_available()
            else []
        ),
        "dataloader_generator": (
            loader_generator.get_state().cpu()
            if isinstance(loader_generator, torch.Generator)
            else None
        ),
    }


def _restore_rng_state(
    state: Mapping[str, Any],
    train_loader: DataLoader,
    device: torch.device,
) -> None:
    try:
        random.setstate(_as_tuple(state["python"]))
        numpy_state = state["numpy"]
        np.random.set_state(
            (
                numpy_state["algorithm"],
                np.asarray(numpy_state["keys"], dtype=np.uint32),
                int(numpy_state["position"]),
                int(numpy_state["has_gaussian"]),
                float(numpy_state["cached_gaussian"]),
            )
        )
        torch.set_rng_state(state["torch"].cpu())
        cuda_states = state.get("cuda", [])
        if device.type == "cuda" and cuda_states:
            torch.cuda.set_rng_state_all([item.cpu() for item in cuda_states])
        generator_state = state.get("dataloader_generator")
        if generator_state is not None:
            generator = getattr(train_loader, "generator", None)
            if not isinstance(generator, torch.Generator):
                raise TrainingPipelineError(
                    "Checkpoint contains a DataLoader RNG state, but the "
                    "current training loader has no generator."
                )
            generator.set_state(generator_state.cpu())
    except (KeyError, TypeError, ValueError, RuntimeError) as error:
        if isinstance(error, TrainingPipelineError):
            raise
        raise TrainingPipelineError(
            f"Could not restore checkpoint random state: {error}"
        ) from error


def _as_tuple(value: Any) -> tuple[Any, ...]:
    if isinstance(value, tuple):
        return tuple(
            _as_tuple(item) if isinstance(item, (list, tuple)) else item
            for item in value
        )
    if isinstance(value, list):
        return tuple(
            _as_tuple(item) if isinstance(item, (list, tuple)) else item
            for item in value
        )
    raise TypeError("Random state must be a tuple or list.")


def _write_history(
    history: list[dict[str, int | float | None]],
    path: Path,
) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            writer = csv.DictWriter(temporary_file, fieldnames=HISTORY_FIELDS)
            writer.writeheader()
            writer.writerows(history)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _write_metric_plots(
    history: list[dict[str, int | float | None]],
    loss_path: Path,
    accuracy_path: Path,
) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    epochs = [int(record["epoch"]) for record in history]
    _save_plot(
        plt,
        epochs,
        [float(record["training_loss"]) for record in history],
        [float(record["validation_loss"]) for record in history],
        "Loss",
        "Loss",
        loss_path,
    )
    _save_plot(
        plt,
        epochs,
        [float(record["training_accuracy"]) for record in history],
        [float(record["validation_accuracy"]) for record in history],
        "Accuracy",
        "Accuracy",
        accuracy_path,
    )


def _save_plot(
    pyplot: Any,
    epochs: list[int],
    training_values: list[float],
    validation_values: list[float],
    title: str,
    y_label: str,
    path: Path,
) -> None:
    temporary_path: Path | None = None
    figure, axis = pyplot.subplots()
    try:
        axis.plot(epochs, training_values, label="Training")
        axis.plot(epochs, validation_values, label="Validation")
        axis.set_title(title)
        axis.set_xlabel("Epoch")
        axis.set_ylabel(y_label)
        axis.legend()
        axis.grid(True, alpha=0.25)
        with tempfile.NamedTemporaryFile(
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
        figure.savefig(temporary_path, format="png", dpi=150, bbox_inches="tight")
        os.replace(temporary_path, path)
    finally:
        pyplot.close(figure)
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _peak_gpu_memory(device: torch.device) -> tuple[float | None, float | None]:
    if device.type != "cuda":
        return None, None
    torch.cuda.synchronize(device)
    return (
        torch.cuda.max_memory_allocated(device) / (1024 * 1024),
        torch.cuda.max_memory_reserved(device) / (1024 * 1024),
    )


def _out_of_memory_error(
    error: torch.cuda.OutOfMemoryError,
    config: ClassificationConfig,
    *,
    epoch: int | None,
) -> TrainingOutOfMemoryError:
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    location = (
        f" during epoch {epoch}"
        if epoch is not None
        else " during model/checkpoint initialization"
    )
    return TrainingOutOfMemoryError(
        f"CUDA ran out of memory{location}. Configured batch size is "
        f"{config.training.batch_size}; it was not changed automatically. "
        "Reduce the batch size explicitly or use a smaller model configuration, "
        "then retry."
    )
