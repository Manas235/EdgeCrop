# EdgeCrop ML assets

PlantVillage is managed separately from the API and frontend. The integration
uses the official Hugging Face RGB `color` data and its published train and
test splits. It does not train a model.

## Setup and dataset preparation

From the project root in PowerShell:

```powershell
python -m venv ml\.venv
.\ml\.venv\Scripts\python.exe -m pip install -r ml\requirements.txt
.\ml\.venv\Scripts\python.exe ml\scripts\download_plantvillage.py
.\ml\.venv\Scripts\python.exe ml\scripts\verify_plantvillage.py
.\ml\.venv\Scripts\python.exe ml\scripts\prepare_splits.py
```

`prepare_splits.py` reads the original manifest, stratifies only its published
training records into 90% training and 10% validation (`random_state=42`), and
keeps every published test record unchanged. It validates image paths, class
coverage, duplicates, and split membership before atomically writing
`manifests/training_manifest.csv`. It does not modify source images or the
original manifest.

## Classification configuration

The configuration foundation reads class labels and split counts from the
manifests, checks dataset image paths, and verifies that the prepared test set
matches the official test records. Training settings expose only the `train`
and `validation` split names; the inference settings are separate.

From the project root, load the defaults or override training options without
starting training:

```python
from ml.configs import TrainingOptions, load_classification_config

config = load_classification_config()
smaller_run = load_classification_config(
    training_options=TrainingOptions(batch_size=4, epochs=5)
)
```

CUDA is selected automatically when available. Mixed precision defaults to
enabled on CUDA and disabled on CPU, and can be overridden with
`TrainingOptions(mixed_precision=...)`. Loading the configuration does not
construct a model or download pretrained weights.

## Image data pipeline

`PlantVillageDataset` reads only manifest rows for its requested split and
opens images on demand. It resolves paths within the dataset root, converts
each image to RGB, checks labels against the saved
`manifests/class_mapping.json`, and raises a path-specific error if an image
cannot be decoded.

Training uses resize, random horizontal flip, a small rotation, mild color
jitter, tensor conversion, and ImageNet normalization. Validation and test use
only resize, tensor conversion, and the same normalization. The training
DataLoader factory returns train and validation loaders only;
`create_test_dataloader` is separate to reduce the chance of accidentally
using official test data during training. Loaders default to zero workers for
Windows safety and pin memory only when the configured device is CUDA.

```python
from ml.configs import load_classification_config
from ml.data import create_test_dataloader, create_training_dataloaders

config = load_classification_config()
training_loaders = create_training_dataloaders(config)
test_loader = create_test_dataloader(config)  # Use for evaluation only.
```

## EfficientNet-B0 architecture

`create_efficientnet_b0(config)` builds TorchVision EfficientNet-B0 and replaces
its final linear layer with a head sized from the configured class count. It
returns raw logits. Backbone parameters can be frozen or unfrozen with
`freeze_backbone` and `unfreeze_backbone`; parameter totals are available from
`count_parameters`.

The factory uses the official
`EfficientNet_B0_Weights.DEFAULT` API when `pretrained=True` (the default).
TorchVision downloads the ImageNet weights only when the factory is called and
the weights are not already cached. The default cache is
`torch.hub.get_dir() / "checkpoints"`; set `TORCH_HOME` before starting Python to
choose a different Torch Hub cache root. Use `pretrained=False` for offline
initialization and unit tests. No weights are downloaded merely by importing
the module.

## Training and validation

The training entry point uses only the existing `train` and `validation`
loaders. It never creates or evaluates the official test loader. It trains with
CrossEntropyLoss and AdamW, steps a `ReduceLROnPlateau` scheduler using
validation loss, and stops early when validation loss does not improve.
CUDA mixed precision is enabled only when the configuration selects CUDA;
CUDA out-of-memory errors are reported without changing the configured batch
size.

From the `ml` directory in PowerShell, start a run with the configured defaults
(20 epochs, batch size 8, EfficientNet-B0 ImageNet weights):

```powershell
.\.venv\Scripts\python.exe scripts\train_classifier.py
```

The command downloads pretrained weights only when they are requested and not
already cached. For an explicit smaller run, pass for example
`--epochs 2 --batch-size 4 --no-pretrained`. It is also possible to choose
`--checkpoint-path <path>` or continue a compatible run with
`--resume-from <best-or-latest-checkpoint>`; resume with the same checkpoint
path and training settings. Existing output files are not overwritten unless
they belong to the run being resumed.

Best and latest checkpoints, the CSV history, and loss/accuracy plots are
written alongside the selected checkpoint. Checkpoints include model,
optimizer, scheduler, scaler, class mapping, training settings, early-stopping
state, and random-number-generator state. They are loaded with PyTorch's
`weights_only=True` option and written atomically. Training history is updated
after every epoch so an interrupted run can be resumed.

Reproducibility seeds Python, NumPy, and PyTorch and requests deterministic
operations where supported. This may reduce throughput; unsupported
deterministic operations emit warnings rather than preventing a run. The
default `--num-workers 0` also gives the most predictable augmentation sequence
when resuming; worker processes may not reproduce their exact random sequence
across a restart.
training script does not use or report test metrics; evaluate the official test
set only in a separately approved evaluation stage.

Run the ML utility tests after installing the development requirements:

```powershell
.\ml\.venv\Scripts\python.exe -m pip install -r ml\requirements-dev.txt
.\ml\.venv\Scripts\python.exe -m pytest ml\tests
```

The download script uses the Hugging Face `datasets` library and pins the
dataset repository revision recorded in `dataset_info.json`. At that revision,
the loader exposes text paths under `default` rather than decoded images under
`color`. The script selects only `raw/color/` paths and checks each split
against the published `color_train.txt` and `color_test.txt` files before
copying original image bytes from the source archive. The published train and
test assignments are kept separate; no random split is created. Hugging Face's
download cache is kept under the dataset metadata directory for reuse.

Raw source images are materialized under
`ml/datasets/disease_classification/plantvillage/raw/color/`. The `processed/` directory is reserved for a later approved preprocessing
stage and is not populated here. Dataset images and the Hugging Face cache are
excluded from version control; manifests, aggregate metadata, and reports are
retained. The source paths do not provide leaf identifiers, so that manifest
field is left blank rather than inferred.

## License and attribution

The Hugging Face dataset card declares **CC BY-SA 3.0**. Attribute the
PlantVillage dataset to Sharada P. Mohanty, David P. Hughes, and Marcel Salathé,
and include the dataset source and paper citation when redistributing or
publishing derived material. CC BY-SA requires applicable adaptations to be
shared under the same license. Review the current dataset card and license
before external redistribution:

- Dataset: <https://huggingface.co/datasets/mohanty/PlantVillage>
- License: <https://creativecommons.org/licenses/by-sa/3.0/>
- Paper: <https://doi.org/10.3389/fpls.2016.01419>

The metadata service returns aggregate dataset information only. It does not
serve image files or the image manifest.
