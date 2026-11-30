import json
from pathlib import Path

from ml.metadata_service import get_plantvillage_metadata
from ml.preprocessing.plantvillage import DATASET_ROOT, parse_source_image_path


def test_plantvillage_assets_are_stored_inside_ml_directory() -> None:
    expected_root = (
        Path(__file__).resolve().parents[1]
        / "datasets"
        / "disease_classification"
        / "plantvillage"
    )
    assert DATASET_ROOT == expected_root


def test_source_path_yields_original_class_labels() -> None:
    assert parse_source_image_path(
        "raw/color/Apple___Apple_scab/0001.JPG"
    ) == ("Apple___Apple_scab", "Apple", "Apple_scab")


def test_metadata_service_returns_aggregate_metadata_only(tmp_path) -> None:
    info_path = tmp_path / "dataset_info.json"
    info_path.write_text(
        json.dumps(
            {
                "name": "PlantVillage",
                "dataset_id": "mohanty/PlantVillage",
                "configuration": "color",
                "status": "verified",
                "image_count": 2,
                "split_counts": {"train": 1, "test": 1},
                "class_count": 2,
                "supported_crops": ["Apple"],
                "disease_categories": ["Apple_scab", "healthy"],
                "source": "https://huggingface.co/datasets/mohanty/PlantVillage",
                "license": "CC BY-SA 3.0",
                "license_url": "https://creativecommons.org/licenses/by-sa/3.0/",
                "attribution": "PlantVillage authors",
                "images_per_class": {"private-image-path": {"train": 1}},
                "manifest_file": "manifests/dataset_manifest.csv",
            }
        ),
        encoding="utf-8",
    )

    metadata = get_plantvillage_metadata(info_path)

    assert metadata["image_count"] == 2
    assert metadata["split_counts"] == {"train": 1, "test": 1}
    assert "images_per_class" not in metadata
    assert "manifest_file" not in metadata

