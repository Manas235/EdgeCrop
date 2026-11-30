import json
from dataclasses import replace
from pathlib import Path
from types import MappingProxyType

import pytest
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from ml.configs.classification_config import (
    ClassificationConfig,
    ClassificationDatasetConfig,
    ClassificationInferenceConfig,
    ClassificationTrainingConfig,
)
from ml.data import TrainingDataLoaders
from ml.training import (
    EarlyStopping,
    TrainingPipelineError,
    TrainingRunOptions,
    create_lr_scheduler,
    train_model,
    train_one_epoch,
    validate_one_epoch,
)


class TaggedTensorDataset(TensorDataset):
    def __init__(
        self,
        inputs: torch.Tensor,
        labels: torch.Tensor,
        split: str,
    ) -> None:
        super().__init__(inputs, labels)
        self.split = split


def make_config(tmp_path: Path, *, epochs: int = 1) -> ClassificationConfig:
    class_names = ("class_0", "class_1")
    manifest_directory = tmp_path / "manifests"
    manifest_directory.mkdir(exist_ok=True)
    (manifest_directory / "class_mapping.json").write_text(
        json.dumps(
            {
                "class_to_index": {"class_0": 0, "class_1": 1},
                "index_to_class": {"0": "class_0", "1": "class_1"},
            }
        ),
        encoding="utf-8",
    )
    manifest_path = manifest_directory / "training_manifest.csv"
    dataset = ClassificationDatasetConfig(
        root=tmp_path,
        original_manifest=manifest_directory / "dataset_manifest.csv",
        prepared_manifest=manifest_path,
        class_names=class_names,
        split_counts=MappingProxyType(
            {"train": 4, "validation": 2, "test": 2}
        ),
    )
    training = ClassificationTrainingConfig(
        model_name="efficientnet_b0",
        num_classes=2,
        image_size=(224, 224),
        batch_size=2,
        optimizer="AdamW",
        learning_rate=0.01,
        weight_decay=0.0001,
        epochs=epochs,
        random_seed=42,
        mixed_precision=False,
        device=torch.device("cpu"),
        dataset_root=tmp_path,
        manifest_path=manifest_path,
    )
    inference = ClassificationInferenceConfig(
        model_name="efficientnet_b0",
        num_classes=2,
        image_size=(224, 224),
        device=torch.device("cpu"),
        class_names=class_names,
        checkpoint_path=tmp_path / "checkpoints" / "best.pt",
    )
    return ClassificationConfig(dataset, training, inference)


def make_loaders(
    *,
    train_split: str = "train",
) -> TrainingDataLoaders:
    training_inputs = torch.tensor(
        [[1.0, 0.0], [0.0, 1.0], [1.0, 0.0], [0.0, 1.0]]
    )
    training_labels = torch.tensor([0, 1, 0, 1])
    validation_inputs = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
    validation_labels = torch.tensor([0, 1])
    generator = torch.Generator().manual_seed(42)
    return TrainingDataLoaders(
        train=DataLoader(
            TaggedTensorDataset(training_inputs, training_labels, train_split),
            batch_size=2,
            shuffle=True,
            generator=generator,
        ),
        validation=DataLoader(
            TaggedTensorDataset(validation_inputs, validation_labels, "validation"),
            batch_size=2,
        ),
    )


def test_validation_reports_sample_weighted_loss_and_accuracy() -> None:
    model = nn.Linear(2, 2, bias=False)
    with torch.no_grad():
        model.weight.copy_(torch.tensor([[2.0, 0.0], [0.0, 2.0]]))
    inputs = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
    labels = torch.tensor([0, 1])
    loader = DataLoader(TensorDataset(inputs, labels), batch_size=1)

    metrics = validate_one_epoch(
        model,
        loader,
        nn.CrossEntropyLoss(),
        "cpu",
    )

    assert metrics.samples == 2
    assert metrics.accuracy == 1.0
    assert metrics.loss == pytest.approx(0.1269, abs=0.001)
    assert not model.training


def test_training_epoch_updates_optimizer_parameters() -> None:
    model = nn.Linear(2, 2)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
    inputs = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
    labels = torch.tensor([0, 1])
    loader = DataLoader(TensorDataset(inputs, labels), batch_size=2)
    before = [parameter.detach().clone() for parameter in model.parameters()]

    metrics = train_one_epoch(
        model,
        loader,
        nn.CrossEntropyLoss(),
        optimizer,
        "cpu",
    )

    assert metrics.samples == 2
    assert 0.0 <= metrics.accuracy <= 1.0
    assert any(
        not torch.equal(previous, current)
        for previous, current in zip(before, model.parameters())
    )
    assert model.training


def test_scheduler_reduces_learning_rate_on_validation_plateau() -> None:
    parameter = nn.Parameter(torch.tensor(1.0))
    optimizer = torch.optim.SGD([parameter], lr=0.1)
    scheduler = create_lr_scheduler(
        optimizer,
        patience=0,
        factor=0.5,
        minimum_learning_rate=0.001,
    )

    scheduler.step(1.0)
    scheduler.step(1.0)

    assert optimizer.param_groups[0]["lr"] == pytest.approx(0.05)


def test_early_stopping_tracks_minimum_validation_loss() -> None:
    early_stopping = EarlyStopping(patience=2, min_delta=0.01)

    assert early_stopping.update(1.0)
    assert early_stopping.update(0.995)
    assert not early_stopping.should_stop
    assert not early_stopping.update(1.1)
    assert early_stopping.should_stop
    assert early_stopping.best_loss == 0.995


def test_training_saves_checkpoints_history_and_plots_then_resumes(
    tmp_path: Path,
) -> None:
    config = make_config(tmp_path, epochs=1)
    checkpoint_path = tmp_path / "run" / "classifier.pt"
    options = TrainingRunOptions(
        patience=3,
        scheduler_patience=1,
        pretrained=False,
    )
    first_result = train_model(
        config,
        run_options=options,
        checkpoint_path=checkpoint_path,
        model=nn.Linear(2, 2),
        dataloaders=make_loaders(),
    )

    assert first_result.best_checkpoint.is_file()
    assert first_result.latest_checkpoint.is_file()
    assert first_result.history_csv.is_file()
    assert first_result.loss_plot.is_file()
    assert first_result.accuracy_plot.is_file()
    assert len(first_result.history) == 1
    assert first_result.history[0]["epoch"] == 1
    assert first_result.best_validation_loss >= 0

    checkpoint = torch.load(
        first_result.latest_checkpoint,
        map_location="cpu",
        weights_only=True,
    )
    assert checkpoint["epoch"] == 1
    assert checkpoint["class_to_index"] == {"class_0": 0, "class_1": 1}
    assert checkpoint["best_validation_metric"]["name"] == "validation_loss"
    assert "optimizer_state_dict" in checkpoint
    assert "scheduler_state_dict" in checkpoint
    assert "scaler_state_dict" in checkpoint

    extended_config = replace(
        config,
        training=replace(config.training, epochs=2),
    )
    resumed_result = train_model(
        extended_config,
        run_options=options,
        checkpoint_path=checkpoint_path,
        resume_from=first_result.latest_checkpoint,
        model=nn.Linear(2, 2),
        dataloaders=make_loaders(),
    )

    assert len(resumed_result.history) == 2
    assert resumed_result.history[-1]["epoch"] == 2
    assert resumed_result.best_checkpoint == checkpoint_path.resolve()


def test_training_refuses_official_test_split_as_training_data(
    tmp_path: Path,
) -> None:
    config = make_config(tmp_path)

    with pytest.raises(TrainingPipelineError, match="official test split"):
        train_model(
            config,
            run_options=TrainingRunOptions(pretrained=False),
            checkpoint_path=tmp_path / "should-not-exist" / "best.pt",
            model=nn.Linear(2, 2),
            dataloaders=make_loaders(train_split="test"),
        )

    assert not (tmp_path / "should-not-exist").exists()


def test_training_refuses_to_overwrite_existing_run_artifacts(
    tmp_path: Path,
) -> None:
    config = make_config(tmp_path)
    checkpoint_path = tmp_path / "run" / "classifier.pt"
    train_model(
        config,
        run_options=TrainingRunOptions(pretrained=False),
        checkpoint_path=checkpoint_path,
        model=nn.Linear(2, 2),
        dataloaders=make_loaders(),
    )

    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        train_model(
            config,
            run_options=TrainingRunOptions(pretrained=False),
            checkpoint_path=checkpoint_path,
            model=nn.Linear(2, 2),
            dataloaders=make_loaders(),
        )


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_cuda_training_supports_mixed_precision() -> None:
    model = nn.Linear(2, 2).cuda()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
    scaler = torch.amp.GradScaler(device="cuda")
    inputs = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
    labels = torch.tensor([0, 1])
    loader = DataLoader(TensorDataset(inputs, labels), batch_size=2)

    metrics = train_one_epoch(
        model,
        loader,
        nn.CrossEntropyLoss(),
        optimizer,
        "cuda",
        mixed_precision=True,
        scaler=scaler,
    )

    assert metrics.samples == 2
    assert model.weight.device.type == "cuda"
