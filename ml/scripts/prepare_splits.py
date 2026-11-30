import csv
import math
import os
import sys
import tempfile
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import TypeAlias

from sklearn.model_selection import train_test_split


ML_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = (
    ML_ROOT / "datasets" / "disease_classification" / "plantvillage"
)
SOURCE_MANIFEST = DATASET_ROOT / "manifests" / "dataset_manifest.csv"
OUTPUT_MANIFEST = DATASET_ROOT / "manifests" / "training_manifest.csv"

EXPECTED_TOTAL_RECORDS = 54_305
EXPECTED_CLASS_COUNT = 38
EXPECTED_SOURCE_SPLIT_COUNTS = {"train": 43_596, "test": 10_709}
VALIDATION_FRACTION = 0.10
RANDOM_STATE = 42
REQUIRED_COLUMNS = {"relative_path", "split", "class_label"}

ManifestRecord: TypeAlias = dict[str, str]


class DatasetValidationError(Exception):
    def __init__(self, issues: list[str]) -> None:
        self.issues = issues
        super().__init__("; ".join(issues))


def read_manifest(path: Path) -> tuple[list[str], list[ManifestRecord]]:
    if not path.is_file():
        raise DatasetValidationError([f"Source manifest does not exist: {path}"])

    with path.open("r", encoding="utf-8-sig", newline="") as manifest_file:
        reader = csv.DictReader(manifest_file)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise DatasetValidationError(["Source manifest has no header row."])

        duplicate_columns = sorted(
            column for column, count in Counter(fieldnames).items() if count > 1
        )
        if duplicate_columns:
            raise DatasetValidationError(
                [f"Duplicate manifest columns: {', '.join(duplicate_columns)}"]
            )

        missing_columns = sorted(REQUIRED_COLUMNS - set(fieldnames))
        if missing_columns:
            raise DatasetValidationError(
                [f"Required manifest columns are missing: {', '.join(missing_columns)}"]
            )

        records: list[ManifestRecord] = []
        malformed_rows: list[str] = []
        for line_number, row in enumerate(reader, start=2):
            if None in row:
                malformed_rows.append(
                    f"CSV row {line_number} has more fields than the header."
                )
                continue
            missing_values = [
                column for column in fieldnames if row.get(column) is None
            ]
            if missing_values:
                malformed_rows.append(
                    f"CSV row {line_number} is missing values for: "
                    f"{', '.join(missing_values)}."
                )
                continue
            records.append({column: row[column] for column in fieldnames})

        if malformed_rows:
            raise DatasetValidationError(malformed_rows)

    return fieldnames, records


def validate_source_records(
    records: list[ManifestRecord],
    dataset_root: Path,
) -> tuple[Counter[str], set[str], set[str]]:
    issues: list[str] = []
    split_counts: Counter[str] = Counter()
    train_classes: set[str] = set()
    test_classes: set[str] = set()
    seen_paths: set[str] = set()
    missing_paths: list[str] = []
    resolved_root = dataset_root.resolve()

    if len(records) != EXPECTED_TOTAL_RECORDS:
        issues.append(
            f"Expected {EXPECTED_TOTAL_RECORDS:,} source records; found {len(records):,}."
        )

    for row_number, record in enumerate(records, start=2):
        relative_path = record["relative_path"].strip()
        split = record["split"].strip()
        class_label = record["class_label"].strip()

        if split not in EXPECTED_SOURCE_SPLIT_COUNTS:
            issues.append(
                f"CSV row {row_number} has unsupported source split {split!r}."
            )
        else:
            split_counts[split] += 1
            if split == "train":
                train_classes.add(class_label)
            elif split == "test":
                test_classes.add(class_label)

        if not class_label:
            issues.append(f"CSV row {row_number} has an empty class_label.")

        if not relative_path:
            missing_paths.append(f"CSV row {row_number}: empty relative_path")
            continue
        if "\\" in relative_path:
            issues.append(
                f"CSV row {row_number} has a non-POSIX relative_path: "
                f"{relative_path!r}."
            )
            continue

        parsed_path = PurePosixPath(relative_path)
        if parsed_path.is_absolute() or ".." in parsed_path.parts:
            issues.append(
                f"CSV row {row_number} has an unsafe relative_path: "
                f"{relative_path!r}."
            )
            continue

        path_key = parsed_path.as_posix().casefold()
        if path_key in seen_paths:
            issues.append(f"Duplicate image record path: {relative_path}")
        seen_paths.add(path_key)

        image_path = dataset_root.joinpath(*parsed_path.parts).resolve()
        try:
            image_path.relative_to(resolved_root)
        except ValueError:
            issues.append(
                f"Image path resolves outside the dataset directory: {relative_path}"
            )
            continue
        if not image_path.is_file():
            missing_paths.append(relative_path)

    if missing_paths:
        examples = ", ".join(missing_paths[:5])
        more = " ..." if len(missing_paths) > 5 else ""
        issues.append(
            f"Missing image paths: {len(missing_paths)}. Examples: {examples}{more}"
        )

    if split_counts != Counter(EXPECTED_SOURCE_SPLIT_COUNTS):
        issues.append(
            "Source split counts differ from the published manifest: "
            f"expected {EXPECTED_SOURCE_SPLIT_COUNTS}, found {dict(split_counts)}."
        )

    source_classes = train_classes | test_classes
    if len(source_classes) != EXPECTED_CLASS_COUNT:
        issues.append(
            f"Expected {EXPECTED_CLASS_COUNT} source classes; found {len(source_classes)}."
        )
    if train_classes != source_classes:
        issues.append("At least one source class is absent from the original training split.")
    if test_classes != source_classes:
        unsupported = sorted(source_classes - test_classes)
        issues.append(
            "At least one source class is absent from the original test split: "
            + ", ".join(unsupported)
        )

    if issues:
        raise DatasetValidationError(issues)

    return split_counts, train_classes, test_classes


def prepare_records(
    records: list[ManifestRecord],
    fieldnames: list[str],
    train_classes: set[str],
    test_classes: set[str],
) -> tuple[list[ManifestRecord], Counter[str], dict[str, Counter[str]]]:
    source_train_indices = [
        index for index, record in enumerate(records) if record["split"] == "train"
    ]
    source_train_labels = [records[index]["class_label"] for index in source_train_indices]
    source_train_class_counts = Counter(source_train_labels)
    if any(count < 2 for count in source_train_class_counts.values()):
        raise DatasetValidationError(
            ["Each training class needs at least two records for stratified splitting."]
        )

    try:
        _, validation_indices = train_test_split(
            source_train_indices,
            test_size=VALIDATION_FRACTION,
            random_state=RANDOM_STATE,
            stratify=source_train_labels,
        )
    except ValueError as error:
        raise DatasetValidationError(
            [f"Could not create the stratified train/validation split: {error}"]
        ) from error

    validation_index_set = set(validation_indices)
    prepared_records = []
    for index, record in enumerate(records):
        prepared_record = record.copy()
        if index in validation_index_set:
            prepared_record["split"] = "validation"
        prepared_records.append(prepared_record)

    issues: list[str] = []
    if len(prepared_records) != EXPECTED_TOTAL_RECORDS:
        issues.append(
            f"Prepared record count is {len(prepared_records):,}; "
            f"expected {EXPECTED_TOTAL_RECORDS:,}."
        )

    split_counts = Counter(record["split"] for record in prepared_records)
    expected_validation_count = math.ceil(
        len(source_train_indices) * VALIDATION_FRACTION
    )
    expected_counts = {
        "train": len(source_train_indices) - expected_validation_count,
        "validation": expected_validation_count,
        "test": EXPECTED_SOURCE_SPLIT_COUNTS["test"],
    }
    if split_counts != Counter(expected_counts):
        issues.append(
            f"Prepared split counts differ from expected counts: "
            f"expected {expected_counts}, found {dict(split_counts)}."
        )

    expected_classes = {
        "train": train_classes,
        "validation": train_classes,
        "test": test_classes,
    }
    per_class_counts: dict[str, Counter[str]] = {}
    for class_label in sorted(train_classes | test_classes):
        counts = Counter(
            record["split"]
            for record in prepared_records
            if record["class_label"] == class_label
        )
        per_class_counts[class_label] = counts
        for split, supported_classes in expected_classes.items():
            if class_label in supported_classes and counts[split] == 0:
                issues.append(
                    f"Class {class_label!r} is missing from supported split {split!r}."
                )

    source_test_records = [
        tuple(record[column] for column in fieldnames)
        for record in records
        if record["split"] == "test"
    ]
    prepared_test_records = [
        tuple(record[column] for column in fieldnames)
        for record in prepared_records
        if record["split"] == "test"
    ]
    if source_test_records != prepared_test_records:
        issues.append("Original test records were changed or reordered.")

    paths_by_split = {
        split: {
            record["relative_path"].casefold()
            for record in prepared_records
            if record["split"] == split
        }
        for split in ("train", "validation", "test")
    }
    split_names = tuple(paths_by_split)
    for left_index, left_split in enumerate(split_names):
        for right_split in split_names[left_index + 1 :]:
            overlap = paths_by_split[left_split] & paths_by_split[right_split]
            if overlap:
                issues.append(
                    f"{len(overlap)} image records occur in both "
                    f"{left_split!r} and {right_split!r}."
                )

    if issues:
        raise DatasetValidationError(issues)

    return prepared_records, split_counts, per_class_counts


def write_manifest_atomically(
    path: Path,
    fieldnames: list[str],
    records: list[ManifestRecord],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            writer = csv.DictWriter(
                temporary_file,
                fieldnames=fieldnames,
                lineterminator="\n",
                extrasaction="raise",
            )
            writer.writeheader()
            writer.writerows(records)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def main() -> int:
    try:
        fieldnames, source_records = read_manifest(SOURCE_MANIFEST)
        _, train_classes, test_classes = validate_source_records(
            source_records,
            DATASET_ROOT,
        )
        prepared_records, split_counts, per_class_counts = prepare_records(
            source_records,
            fieldnames,
            train_classes,
            test_classes,
        )
        write_manifest_atomically(OUTPUT_MANIFEST, fieldnames, prepared_records)
    except DatasetValidationError as error:
        print("Validation failed; no training manifest was written.", file=sys.stderr)
        for issue in error.issues:
            print(f"- {issue}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"Could not read or write the manifest: {error}", file=sys.stderr)
        return 1

    print(f"Total records: {sum(split_counts.values()):,}")
    print(f"Number of classes: {len(per_class_counts)}")
    print(f"Training record count: {split_counts['train']:,}")
    print(f"Validation record count: {split_counts['validation']:,}")
    print(f"Test record count: {split_counts['test']:,}")
    print("\nPer-class split distribution (class | train | validation | test):")
    for class_label, counts in per_class_counts.items():
        print(
            f"{class_label} | {counts['train']:,} | "
            f"{counts['validation']:,} | {counts['test']:,}"
        )
    print("\nMissing image paths: 0")
    print(f"Output file: {OUTPUT_MANIFEST.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
