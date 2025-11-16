"""Merge structured outputs into final submission.csv."""

from __future__ import annotations

import csv
from pathlib import Path


TRAINING_PATH = Path("data/output/submissions/training_structured.csv")
ROUND1_PATH = Path("data/output/submissions/round1_structured.csv")
ROUND2_PATH = Path("data/output/submissions/round2_structured.csv")
OUTPUT_PATH = Path("submission.csv")
TOTAL_ROWS = 50
MAX_COLS = 5


def load_rows(path: Path) -> dict[int, list[str]]:
    """Load structured CSV into a dict keyed by row_index."""
    rows: dict[int, list[str]] = {}
    if not path.exists():
        return rows

    with path.open("r", encoding="utf-8") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            idx = int(row["row_index"])
            values = [row.get(f"col_{i}", "") for i in range(1, MAX_COLS + 1)]
            rows[idx] = [str(idx), *values]
    return rows


def main() -> None:
    rows = {}
    for path in (TRAINING_PATH, ROUND1_PATH, ROUND2_PATH):
        rows.update(load_rows(path))

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    header = ["row_index", *[f"col_{i}" for i in range(1, MAX_COLS + 1)]]

    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(header)
        for idx in range(TOTAL_ROWS):
            if idx in rows:
                writer.writerow(rows[idx])
            else:
                writer.writerow([str(idx), *[""] * MAX_COLS])

    print(f"Wrote merged submission with {TOTAL_ROWS} rows to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

