import json
from pathlib import Path
from typing import Any

from ml.preprocessing.plantvillage import DATASET_ROOT


DEFAULT_INFO_PATH = DATASET_ROOT / "metadata" / "dataset_info.json"


def get_plantvillage_metadata(
    info_path: Path = DEFAULT_INFO_PATH,
) -> dict[str, Any]:
    info = json.loads(info_path.read_text(encoding="utf-8"))
    split_counts = info["split_counts"]
    return {
        "name": info["name"],
        "dataset_id": info["dataset_id"],
        "configuration": info["configuration"],
        "status": info["status"],
        "image_count": info["image_count"],
        "split_counts": {
            "train": split_counts.get("train", 0),
            "test": split_counts.get("test", 0),
        },
        "class_count": info["class_count"],
        "supported_crops": info["supported_crops"],
        "disease_categories": info["disease_categories"],
        "source": info["source"],
        "license": info["license"],
        "license_url": info["license_url"],
        "attribution": info["attribution"],
    }
