"""Merge completed cohort block reports without changing their source rows."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from evaluation.result_paths import trial_directory
from batch_schema import COHORT_COLUMNS


def merge_cohort(batch_ids: list[str], *, root: Path = ROOT) -> dict:
    if not batch_ids or len(batch_ids) != len(set(batch_ids)):
        raise ValueError("Supply one or more distinct cohort block IDs")
    rows = []
    for batch_id in batch_ids:
        match = re.fullmatch(r"eval-cohort-(\d{4})-(\d{4})", batch_id)
        if not match or int(match.group(1)) > int(match.group(2)):
            raise ValueError(f"Invalid cohort block ID: {batch_id}")
        first_position, last_position = map(int, match.groups())
        report_path = trial_directory(root / "evaluation" / "results", batch_id) / "fork_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report.get("evaluation_id") != batch_id:
            raise ValueError(f"Report identity mismatch: {batch_id}")
        report_rows = list(report.get("repositories", {}).items())
        if len(report_rows) != last_position - first_position + 1:
            raise ValueError(f"Report row count does not match block ID: {batch_id}")
        for offset, (repo_id, record) in enumerate(report_rows):
            stats = record.get("run_statistics", {})
            row = {"evaluation_id": batch_id, "source_position": first_position + offset, "repo_id": repo_id,
                   "status": record.get("status", "UNKNOWN"),
                   "admitted_arms": ",".join(record.get("admitted_arms", []))}
            for arm in ("A", "B", "C"):
                metrics = stats.get(arm, {})
                row[f"{arm}_comparable"] = metrics.get("comparable")
                row[f"{arm}_median_elapsed_seconds"] = metrics.get("median_elapsed_seconds")
                row[f"{arm}_median_runner_seconds"] = metrics.get("median_runner_seconds")
            a, b, c = (stats.get(arm, {}).get("median_elapsed_seconds") for arm in ("A", "B", "C"))
            row["B_elapsed_saving_percent_vs_A"] = 100 * (a-b) / a if a and b is not None else ""
            row["C_elapsed_saving_percent_vs_A"] = 100 * (a-c) / a if a and c is not None else ""
            row["C_elapsed_saving_percent_vs_B"] = 100 * (b-c) / b if b and c is not None else ""
            rows.append(row)
    repo_ids = [row["repo_id"].casefold() for row in rows]
    if len(repo_ids) != len(set(repo_ids)):
        raise ValueError("Duplicate repository found across cohort reports")
    output = root / "evaluation" / "results" / "cohort" / "published"
    output.mkdir(parents=True, exist_ok=True)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=COHORT_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = buffer.getvalue().encode("utf-8")
    temporary = output / "cohort_results.csv.tmp"
    temporary.write_bytes(raw)
    os.replace(temporary, output / "cohort_results.csv")
    summary = {"batch_ids": batch_ids, "row_count": len(rows),
               "csv_sha256": hashlib.sha256(raw).hexdigest(),
               "status_counts": {status: sum(row["status"] == status for row in rows)
                                 for status in sorted({row["status"] for row in rows})}}
    temp_manifest = output / "manifest.json.tmp"
    temp_manifest.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    os.replace(temp_manifest, output / "manifest.json")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-ids", nargs="+", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(merge_cohort(args.batch_ids), indent=2))
        return 0
    except (OSError, ValueError, csv.Error, json.JSONDecodeError) as exc:
        print(f"Cohort merge rejected: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
