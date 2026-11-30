import argparse
import sys
from dataclasses import replace
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.configs import TrainingOptions, load_classification_config
from ml.training import TrainingRunOptions, train_model


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def _non_negative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be a non-negative integer")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Train EfficientNet-B0 using only the PlantVillage training and "
            "validation splits."
        )
    )
    parser.add_argument("--epochs", type=_positive_int)
    parser.add_argument("--batch-size", type=_positive_int)
    parser.add_argument("--checkpoint-path", type=Path)
    parser.add_argument("--resume-from", type=Path)
    parser.add_argument(
        "--early-stopping-patience",
        type=_positive_int,
        default=5,
    )
    parser.add_argument(
        "--scheduler-patience",
        type=_non_negative_int,
        default=2,
    )
    parser.add_argument("--num-workers", type=_non_negative_int, default=0)
    parser.add_argument("--freeze-backbone", action="store_true")
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument(
        "--device",
        choices=("auto", "cpu", "cuda"),
        default="auto",
    )
    parser.add_argument(
        "--mixed-precision",
        action=argparse.BooleanOptionalAction,
        default=None,
    )
    return parser


def main() -> int:
    parser = build_parser()
    arguments = parser.parse_args()
    configured_options = TrainingOptions()
    overrides = {}
    if arguments.epochs is not None:
        overrides["epochs"] = arguments.epochs
    if arguments.batch_size is not None:
        overrides["batch_size"] = arguments.batch_size
    if arguments.device != "auto":
        overrides["device_preference"] = arguments.device
    if arguments.mixed_precision is not None:
        overrides["mixed_precision"] = arguments.mixed_precision

    try:
        config = load_classification_config(
            training_options=replace(configured_options, **overrides)
        )
        result = train_model(
            config,
            run_options=TrainingRunOptions(
                patience=arguments.early_stopping_patience,
                scheduler_patience=arguments.scheduler_patience,
                num_workers=arguments.num_workers,
                pretrained=not arguments.no_pretrained,
                freeze_backbone=arguments.freeze_backbone,
            ),
            checkpoint_path=arguments.checkpoint_path,
            resume_from=arguments.resume_from,
        )
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(2, f"Training aborted: {error}\n")

    print(f"Best checkpoint: {result.best_checkpoint}")
    print(f"Latest checkpoint: {result.latest_checkpoint}")
    print(f"Training history: {result.history_csv}")
    print(f"Loss plot: {result.loss_plot}")
    print(f"Accuracy plot: {result.accuracy_plot}")
    print(
        f"Best validation loss: {result.best_validation_loss:.4f}; "
        f"accuracy: {result.best_validation_accuracy:.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
