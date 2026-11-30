import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from preprocessing.plantvillage import (  # noqa: E402
    DATASET_ROOT,
    verify_dataset,
    write_integrity_outputs,
)


def main() -> int:
    integrity, issues = verify_dataset(DATASET_ROOT)
    info = write_integrity_outputs(DATASET_ROOT, integrity, issues)
    print(
        "Integrity result: "
        f"{info['status']}; {info['image_count']:,} manifest rows; "
        f"{integrity['missing_images']} missing; {integrity['corrupted_images']} corrupted; "
        f"{integrity['unexpected_image_files']} unexpected."
    )
    return 0 if info["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
