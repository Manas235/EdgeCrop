import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from pathlib import Path
from pathlib import PurePosixPath
from typing import Any

from PIL import Image, UnidentifiedImageError


ML_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = (
    ML_ROOT
    / "datasets"
    / "disease_classification"
    / "plantvillage"
)
SOURCE_DATASET = "mohanty/PlantVillage"
SOURCE_REVISION = "9e97599868962bd0079b8db4b7f1efa9185fa1e7"
SOURCE_URL = "https://huggingface.co/datasets/mohanty/PlantVillage"
CONFIGURATION = "color"
EXPECTED_SPLIT_COUNTS = {"train": 43_596, "test": 10_709}
MANIFEST_FIELDS = [
    "relative_path",
    "source_image_path",
    "split",
    "class_index",
    "class_label",
    "crop",
    "disease",
    "leaf_id",
    "width",
    "height",
    "mode",
    "image_valid",
    "integrity_error",
]


def directory_paths(dataset_root: Path = DATASET_ROOT) -> dict[str, Path]:
    return {
        "root": dataset_root,
        "raw": dataset_root / "raw",
        "processed": dataset_root / "processed",
        "manifests": dataset_root / "manifests",
        "metadata": dataset_root / "metadata",
        "cache": dataset_root / "metadata" / "huggingface_cache",
    }


def create_directory_structure(dataset_root: Path = DATASET_ROOT) -> dict[str, Path]:
    paths = directory_paths(dataset_root)
    for key in ("raw", "processed", "manifests", "metadata", "cache"):
        paths[key].mkdir(parents=True, exist_ok=True)
    return paths


def parse_source_image_path(source_image_path: str) -> tuple[str, str, str]:
    if "\\" in source_image_path:
        raise ValueError(f"Unexpected source image path: {source_image_path}")

    source_path = PurePosixPath(source_image_path)
    if (
        len(source_path.parts) != 4
        or source_path.parts[:2] != ("raw", "color")
        or ".." in source_path.parts
    ):
        raise ValueError(f"Unexpected source image path: {source_image_path}")

    class_label = source_path.parts[2]
    crop, separator, disease = class_label.partition("___")
    if not separator or not crop or not disease:
        raise ValueError(f"Unexpected PlantVillage class label: {class_label}")
    return class_label, crop, disease


def inspect_image(image_bytes: bytes) -> dict[str, Any]:
    with Image.open(io.BytesIO(image_bytes)) as image:
        image.verify()

    with Image.open(io.BytesIO(image_bytes)) as image:
        image.load()
        return {
            "width": image.width,
            "height": image.height,
            "mode": image.mode,
        }


def split_assignment_hash(paths: list[str]) -> str:
    content = "\n".join(sorted(paths)).encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def verify_dataset(dataset_root: Path = DATASET_ROOT) -> tuple[dict[str, Any], list[dict[str, str]]]:
    paths = directory_paths(dataset_root)
    manifest_path = paths["manifests"] / "dataset_manifest.csv"
    info_path = paths["metadata"] / "dataset_info.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Dataset manifest not found: {manifest_path}")
    if not info_path.is_file():
        raise FileNotFoundError(f"Dataset metadata not found: {info_path}")

    info = json.loads(info_path.read_text(encoding="utf-8"))
    split_counts: Counter[str] = Counter()
    class_counts: dict[str, Counter[str]] = defaultdict(Counter)
    crop_names: set[str] = set()
    disease_names: set[str] = set()
    leaf_ids_by_split: dict[str, set[str]] = defaultdict(set)
    source_paths_by_split: dict[str, list[str]] = defaultdict(list)
    manifest_paths: set[str] = set()
    issues: list[dict[str, str]] = []
    image_count = 0
    missing_count = 0
    corrupted_count = 0
    dimension_counts: Counter[str] = Counter()
    mode_counts: Counter[str] = Counter()

    with manifest_path.open("r", encoding="utf-8", newline="") as manifest_file:
        reader = csv.DictReader(manifest_file)
        if reader.fieldnames != MANIFEST_FIELDS:
            raise ValueError("The dataset manifest columns do not match the expected schema.")

        for row_number, row in enumerate(reader, start=2):
            image_count += 1
            split = row["split"]
            relative_path = row["relative_path"]
            source_image_path = row["source_image_path"]
            split_counts[split] += 1
            class_counts[row["class_label"]][split] += 1
            crop_names.add(row["crop"])
            disease_names.add(row["disease"])
            source_paths_by_split[split].append(source_image_path)
            if row["integrity_error"]:
                issues.append(
                    {
                        "path": relative_path,
                        "issue": f"preparation:{row['integrity_error']}",
                    }
                )
            if row["leaf_id"]:
                leaf_ids_by_split[split].add(row["leaf_id"])

            if relative_path in manifest_paths:
                issues.append({"path": relative_path, "issue": "duplicate_manifest_path"})
            manifest_paths.add(relative_path)

            image_path = (paths["root"] / Path(relative_path)).resolve()
            if paths["root"].resolve() not in image_path.parents:
                issues.append({"path": relative_path, "issue": "path_outside_dataset_root"})
                missing_count += 1
                continue
            if not image_path.is_file():
                missing_count += 1
                issues.append({"path": relative_path, "issue": "missing"})
                continue

            try:
                dimensions = inspect_image(image_path.read_bytes())
            except (OSError, SyntaxError, UnidentifiedImageError, ValueError) as error:
                corrupted_count += 1
                issues.append(
                    {
                        "path": relative_path,
                        "issue": f"corrupted:{type(error).__name__}",
                    }
                )
                continue

            dimension_key = f"{dimensions['width']}x{dimensions['height']}"
            dimension_counts[dimension_key] += 1
            mode_counts[dimensions["mode"]] += 1
            if row["width"] != str(dimensions["width"]) or row["height"] != str(dimensions["height"]):
                issues.append({"path": relative_path, "issue": "manifest_dimensions_mismatch"})
            if row["mode"] != dimensions["mode"]:
                issues.append({"path": relative_path, "issue": "manifest_mode_mismatch"})

    expected_splits = info["split_counts"]
    split_count_mismatches = {
        split: {"expected": expected, "actual": split_counts.get(split, 0)}
        for split, expected in expected_splits.items()
        if split_counts.get(split, 0) != expected
    }
    if split_count_mismatches:
        for split, counts in split_count_mismatches.items():
            issues.append(
                {
                    "path": split,
                    "issue": f"split_count_mismatch:{counts['actual']}!={counts['expected']}",
                }
            )

    assignment_hashes = {
        split: split_assignment_hash(source_paths_by_split.get(split, []))
        for split in expected_splits
    }
    expected_assignment_hashes = info.get("split_assignment_sha256", {})
    for split, expected_hash in expected_assignment_hashes.items():
        if assignment_hashes.get(split) != expected_hash:
            issues.append({"path": split, "issue": "split_assignment_hash_mismatch"})

    all_leaf_splits = set(leaf_ids_by_split)
    if info.get("leaf_identifier_available") and {"train", "test"}.issubset(all_leaf_splits):
        leaf_overlap_count = len(leaf_ids_by_split["train"] & leaf_ids_by_split["test"])
    else:
        leaf_overlap_count = None

    actual_image_paths = {
        path.relative_to(paths["root"]).as_posix()
        for path in paths["raw"].rglob("*")
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}
    }
    unexpected_files = sorted(actual_image_paths - manifest_paths)
    for unexpected_path in unexpected_files:
        issues.append({"path": unexpected_path, "issue": "not_in_manifest"})

    integrity = {
        "status": "verified" if not issues else "integrity_issues",
        "manifest_rows": image_count,
        "images_found": image_count - missing_count,
        "missing_images": missing_count,
        "corrupted_images": corrupted_count,
        "unexpected_image_files": len(unexpected_files),
        "leaf_id_overlap_between_train_test": leaf_overlap_count,
        "split_counts": {split: split_counts.get(split, 0) for split in expected_splits},
        "split_assignment_sha256": assignment_hashes,
        "dimensions": dict(sorted(dimension_counts.items())),
        "image_modes": dict(sorted(mode_counts.items())),
        "class_count": len(class_counts),
        "crop_count": len(crop_names),
        "disease_category_count": len(disease_names),
        "issue_count": len(issues),
    }
    return integrity, issues


def write_integrity_outputs(
    dataset_root: Path,
    integrity: dict[str, Any],
    issues: list[dict[str, str]],
) -> dict[str, Any]:
    paths = directory_paths(dataset_root)
    info_path = paths["metadata"] / "dataset_info.json"
    info = json.loads(info_path.read_text(encoding="utf-8"))
    info["integrity"] = integrity
    info["status"] = integrity["status"]
    write_json(info_path, info)

    issue_path = paths["metadata"] / "integrity_issues.csv"
    with issue_path.open("w", encoding="utf-8", newline="") as issue_file:
        writer = csv.DictWriter(issue_file, fieldnames=["path", "issue"])
        writer.writeheader()
        writer.writerows(issues)

    report_lines = [
        "PlantVillage dataset integrity report",
        f"Dataset: {info['name']} ({info['configuration']})",
        f"Source revision: {info['source_revision']}",
        f"License: {info['license']}",
        f"Verified status: {info['status']}",
        "",
        f"Images in official splits: {info['image_count']}",
        f"Training images: {info['split_counts'].get('train', 0)}",
        f"Test images: {info['split_counts'].get('test', 0)}",
        f"Classes: {info['class_count']}",
        f"Crop species: {len(info['supported_crops'])}",
        f"Disease categories (including healthy): {len(info['disease_categories'])}",
        f"Missing images: {integrity['missing_images']}",
        f"Corrupted images: {integrity['corrupted_images']}",
        f"Unexpected image files: {integrity['unexpected_image_files']}",
        (
            f"Leaf IDs shared across train/test: "
            f"{integrity['leaf_id_overlap_between_train_test']}"
            if integrity["leaf_id_overlap_between_train_test"] is not None
            else "Leaf-ID overlap: unavailable (source path records provide no leaf IDs)"
        ),
        f"Image dimensions: {integrity['dimensions']}",
        f"Image modes: {integrity['image_modes']}",
        "",
        "Official split counts and the dataset card prose differ: the card describes",
        "54,306 images, while its published train/test splits contain 43,596 + 10,709",
        f"= {sum(info['split_counts'].values())}. This integration preserves and reports",
        "the published split rows without randomly recombining them.",
        "",
        "Images per class (train / test / total):",
    ]
    for class_label, counts in sorted(info["images_per_class"].items()):
        report_lines.append(
            f"- {class_label}: {counts['train']} / {counts['test']} / {counts['total']}"
        )
    report_lines.extend(
        [
            "",
            "Attribution: Mohanty, Hughes, and Salathé (2016),",
            "Using deep learning for image-based plant disease detection,",
            "Frontiers in Plant Science 7, DOI: 10.3389/fpls.2016.01419.",
            "License declared by the Hugging Face dataset card: CC BY-SA 3.0.",
            f"Issues are listed in {issue_path.name}.",
        ]
    )
    (paths["metadata"] / "dataset_report.txt").write_text(
        "\n".join(report_lines) + "\n",
        encoding="utf-8",
    )
    return info
