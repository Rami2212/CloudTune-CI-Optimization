"""Read the held-out cohort and choose bounded source-row blocks."""
from __future__ import annotations

import csv
from pathlib import Path

BLOCK_SIZE = 100


def read_cohort(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"repo_id", "split"} <= set(reader.fieldnames or ()):
            raise ValueError("Cohort CSV requires repo_id and split columns")
        rows = list(reader)
    if not rows or any(row.get("split") != "evaluation" for row in rows):
        raise ValueError("Cohort CSV must contain held-out evaluation rows")
    identities = [row["repo_id"].strip().casefold() for row in rows]
    if any(not repo or "/" not in repo for repo in identities) or len(set(identities)) != len(rows):
        raise ValueError("Cohort contains invalid or duplicate repository IDs")
    return rows


def row_blocks(total: int, start: int, stop: int) -> list[tuple[int, int]]:
    if total < 1 or not 1 <= start <= stop <= total:
        raise ValueError(f"Requested range must be within dataset positions 1..{total}")
    result = []
    first = start
    while first <= stop:
        count = min(BLOCK_SIZE, stop - first + 1)
        result.append((first, count))
        first += count
    return result
