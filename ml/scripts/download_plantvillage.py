import ast
import csv
import hashlib
import os
import sys
import zipfile
import zlib
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from preprocessing.plantvillage import (  # noqa: E402
    CONFIGURATION,
    DATASET_ROOT,
    EXPECTED_SPLIT_COUNTS,
    MANIFEST_FIELDS,
    SOURCE_DATASET,
    SOURCE_REVISION,
    SOURCE_URL,
    create_directory_structure,
    inspect_image,
    parse_source_image_path,
    split_assignment_hash,
    verify_dataset,
    write_integrity_outputs,
    write_json,
)

HF_CACHE_ROOT = DATASET_ROOT / "metadata" / "huggingface_cache"
os.environ["HF_HOME"] = str(HF_CACHE_ROOT)
os.environ["HF_HUB_CACHE"] = str(HF_CACHE_ROOT / "hub")
os.environ["HF_DATASETS_CACHE"] = str(HF_CACHE_ROOT / "datasets")

from datasets import load_dataset  # noqa: E402
from huggingface_hub import hf_hub_download  # noqa: E402


LICENSE = "CC BY-SA 3.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/3.0/"
ATTRIBUTION = (
    "Mohanty, Sharada P.; Hughes, David P.; Salathé, Marcel (2016). "
    "Using deep learning for image-based plant disease detection. "
    "Frontiers in Plant Science 7. DOI: 10.3389/fpls.2016.01419."
)
OFFICIAL_PROSE_IMAGE_COUNT = 54_306
OFFICIAL_ARCHIVE_SIZE_BYTES = 2_184_723_441


def published_class_names(cache_dir: Path) -> list[str]:
    script_path = hf_hub_download(
        SOURCE_DATASET,
        "plant_village.py",
        repo_type="dataset",
        revision=SOURCE_REVISION,
        cache_dir=str(cache_dir),
    )
    syntax_tree = ast.parse(Path(script_path).read_text(encoding="utf-8"))
    for node in syntax_tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == "_CLASS_NAMES"
            for target in node.targets
        ):
            continue
        class_names = ast.literal_eval(node.value)
        if isinstance(class_names, list) and all(
            isinstance(name, str) for name in class_names
        ):
            return class_names
    raise ValueError("The pinned source builder does not provide its class mapping.")


def published_color_split(
    split_name: str,
    cache_dir: Path,
) -> tuple[list[str], str]:
    relative_split_path = f"splits/color_{split_name}.txt"
    split_file = Path(
        hf_hub_download(
            SOURCE_DATASET,
            relative_split_path,
            repo_type="dataset",
            revision=SOURCE_REVISION,
            cache_dir=str(cache_dir),
        )
    )
    file_bytes = split_file.read_bytes()
    all_paths = [
        line.strip()
        for line in file_bytes.decode("utf-8").splitlines()
        if line.strip()
    ]
    color_paths = [path for path in all_paths if path.startswith("raw/color/")]
    if len(color_paths) != EXPECTED_SPLIT_COUNTS[split_name]:
        raise ValueError(
            f"The published {split_name} color split has {len(color_paths)} paths; "
            f"expected {EXPECTED_SPLIT_COUNTS[split_name]}."
        )
    return color_paths, hashlib.sha256(file_bytes).hexdigest()


def load_and_validate_splits(cache_dir: Path) -> tuple[dict[str, list[str]], dict[str, str]]:
    print(f"Loading {SOURCE_DATASET} from Hugging Face with datasets.")
    dataset = load_dataset(
        SOURCE_DATASET,
        "default",
        revision=SOURCE_REVISION,
        trust_remote_code=True,
        cache_dir=str(cache_dir.parent / "datasets"),
    )
    if set(dataset.keys()) != set(EXPECTED_SPLIT_COUNTS):
        raise ValueError(
            f"Expected published splits {sorted(EXPECTED_SPLIT_COUNTS)}, "
            f"got {sorted(dataset)}."
        )

    color_paths_by_split: dict[str, list[str]] = {}
    source_split_hashes: dict[str, str] = {}
    for split_name, expected_count in EXPECTED_SPLIT_COUNTS.items():
        split = dataset[split_name]
        if "text" not in split.features:
            raise ValueError(
                f"The loaded {split_name} split has unexpected features: "
                f"{list(split.features)}."
            )
        dataset_paths = []
        for row in split:
            source_path = row["text"]
            if not isinstance(source_path, str):
                raise ValueError(f"Non-text source path in {split_name} split.")
            if source_path.startswith("raw/color/"):
                dataset_paths.append(source_path)

        published_paths, source_hash = published_color_split(split_name, cache_dir)
        if Counter(dataset_paths) != Counter(published_paths):
            raise ValueError(
                f"The datasets {split_name} color paths differ from the "
                "published split file."
            )
        if len(published_paths) != expected_count:
            raise ValueError(f"The published {split_name} split count changed.")
        color_paths_by_split[split_name] = published_paths
        source_split_hashes[split_name] = source_hash

    return color_paths_by_split, source_split_hashes


def main() -> int:
    paths = create_directory_structure(DATASET_ROOT)
    class_names = published_class_names(paths["cache"] / "hub")
    if len(class_names) != 38:
        raise ValueError(f"Expected 38 published classes, got {len(class_names)}.")

    source_paths_by_split, source_split_hashes = load_and_validate_splits(
        paths["cache"] / "hub"
    )
    class_to_index = {class_name: index for index, class_name in enumerate(class_names)}
    observed_classes = {
        parse_source_image_path(source_path)[0]
        for split_paths in source_paths_by_split.values()
        for source_path in split_paths
    }
    if observed_classes != set(class_names):
        raise ValueError("Observed image class directories differ from the source mapping.")

    archive_path = Path(
        hf_hub_download(
            SOURCE_DATASET,
            "data.zip",
            repo_type="dataset",
            revision=SOURCE_REVISION,
            cache_dir=str(paths["cache"] / "hub"),
        )
    )
    archive_size = archive_path.stat().st_size
    if archive_size != OFFICIAL_ARCHIVE_SIZE_BYTES:
        raise ValueError(
            f"The source archive size is {archive_size} bytes; "
            f"expected {OFFICIAL_ARCHIVE_SIZE_BYTES}."
        )

    class_distribution: dict[str, Counter[str]] = {
        class_name: Counter() for class_name in class_names
    }
    crops: set[str] = set()
    disease_categories: set[str] = set()
    dimension_counts: Counter[str] = Counter()
    image_modes: Counter[str] = Counter()
    manifest_path = paths["manifests"] / "dataset_manifest.csv"
    split_counts: dict[str, int] = {}

    with zipfile.ZipFile(archive_path) as archive:
        with manifest_path.open("w", encoding="utf-8", newline="") as manifest_file:
            writer = csv.DictWriter(manifest_file, fieldnames=MANIFEST_FIELDS)
            writer.writeheader()

            for split_name, source_paths in source_paths_by_split.items():
                split_counts[split_name] = len(source_paths)
                print(
                    f"Materializing published {split_name} split: "
                    f"{len(source_paths):,} RGB images."
                )
                for source_image_path in source_paths:
                    class_label, crop, disease = parse_source_image_path(
                        source_image_path
                    )
                    class_index = class_to_index[class_label]
                    class_distribution[class_label][split_name] += 1
                    crops.add(crop)
                    disease_categories.add(disease)

                    relative_image_path = Path(*source_image_path.split("/")[1:])
                    destination = paths["raw"] / relative_image_path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    width: int | str = ""
                    height: int | str = ""
                    mode = ""
                    image_valid = False
                    integrity_error = ""
                    image_bytes: bytes | None = None

                    try:
                        image_bytes = archive.read(source_image_path)
                    except KeyError:
                        integrity_error = "missing_in_source_archive"
                    except (
                        OSError,
                        RuntimeError,
                        EOFError,
                        zipfile.BadZipFile,
                        zlib.error,
                    ) as error:
                        integrity_error = f"source_archive:{type(error).__name__}"

                    if image_bytes is not None:
                        if destination.exists():
                            if destination.read_bytes() != image_bytes:
                                raise FileExistsError(
                                    "Refusing to overwrite different existing data: "
                                    f"{destination}"
                                )
                        else:
                            destination.write_bytes(image_bytes)

                        try:
                            dimensions = inspect_image(image_bytes)
                        except (
                            OSError,
                            SyntaxError,
                            ValueError,
                            zipfile.BadZipFile,
                        ) as error:
                            integrity_error = f"corrupted:{type(error).__name__}"
                        else:
                            width = dimensions["width"]
                            height = dimensions["height"]
                            mode = dimensions["mode"]
                            dimension_counts[f"{width}x{height}"] += 1
                            image_modes[mode] += 1
                            image_valid = True

                    writer.writerow(
                        {
                            "relative_path": (Path("raw") / relative_image_path).as_posix(),
                            "source_image_path": source_image_path,
                            "split": split_name,
                            "class_index": class_index,
                            "class_label": class_label,
                            "crop": crop,
                            "disease": disease,
                            "leaf_id": "",
                            "width": width,
                            "height": height,
                            "mode": mode,
                            "image_valid": str(image_valid).lower(),
                            "integrity_error": integrity_error,
                        }
                    )

    image_count = sum(split_counts.values())
    if image_count != sum(EXPECTED_SPLIT_COUNTS.values()):
        raise ValueError(
            f"Expected {sum(EXPECTED_SPLIT_COUNTS.values())} rows, wrote {image_count}."
        )
    if len(crops) != 14:
        raise ValueError(f"Expected 14 crop species, found {len(crops)}.")

    images_per_class = {
        class_name: {
            "train": class_distribution[class_name].get("train", 0),
            "test": class_distribution[class_name].get("test", 0),
            "total": sum(class_distribution[class_name].values()),
        }
        for class_name in class_names
    }
    class_mapping = {
        "dataset": SOURCE_DATASET,
        "configuration": CONFIGURATION,
        "class_to_index": {
            name: index for index, name in enumerate(class_names)
        },
        "index_to_class": {
            str(index): name for index, name in enumerate(class_names)
        },
        "classes": [
            {
                "index": index,
                "label": class_name,
                "crop": class_name.split("___", 1)[0],
                "disease": class_name.split("___", 1)[1],
            }
            for index, class_name in enumerate(class_names)
        ],
    }
    dataset_info = {
        "name": "PlantVillage",
        "dataset_id": SOURCE_DATASET,
        "configuration": CONFIGURATION,
        "loader_configuration": "default",
        "configuration_note": (
            "The pinned datasets loader exposes text paths under 'default'. "
            "Only raw/color paths were selected; their assignments were checked "
            "against the published color split files."
        ),
        "status": "verification_pending",
        "source": SOURCE_URL,
        "source_revision": SOURCE_REVISION,
        "license": LICENSE,
        "license_url": LICENSE_URL,
        "attribution": ATTRIBUTION,
        "official_prose_image_count": OFFICIAL_PROSE_IMAGE_COUNT,
        "image_count": image_count,
        "class_count": len(class_names),
        "supported_crops": sorted(crops),
        "disease_categories": sorted(disease_categories),
        "split_counts": split_counts,
        "images_per_class": images_per_class,
        "class_mapping_file": "manifests/class_mapping.json",
        "manifest_file": "manifests/dataset_manifest.csv",
        "official_split_assignments_preserved": True,
        "source_split_files": {
            split: {
                "path": f"splits/color_{split}.txt",
                "sha256": source_split_hashes[split],
            }
            for split in source_paths_by_split
        },
        "split_assignment_sha256": {
            split: split_assignment_hash(source_paths_by_split[split])
            for split in source_paths_by_split
        },
        "leaf_identifier_available": False,
        "image_dimensions": dict(sorted(dimension_counts.items())),
        "image_modes": dict(sorted(image_modes.items())),
        "download_archive_size_bytes": archive_size,
        "metadata_generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "integrity": {"status": "verification_pending"},
        "source_card_note": (
            "The card prose states 54,306 images; its published train and test "
            "splits contain 43,596 and 10,709 rows (54,305 total)."
        ),
    }
    write_json(paths["manifests"] / "class_mapping.json", class_mapping)
    write_json(paths["metadata"] / "dataset_info.json", dataset_info)

    integrity, issues = verify_dataset(paths["root"])
    dataset_info = write_integrity_outputs(paths["root"], integrity, issues)
    print(
        "Integrity result: "
        f"{dataset_info['status']}; {dataset_info['image_count']:,} manifest rows; "
        f"{integrity['missing_images']} missing; "
        f"{integrity['corrupted_images']} corrupted."
    )
    return 0 if dataset_info["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
