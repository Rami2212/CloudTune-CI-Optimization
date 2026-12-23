"""Run the held-out cohort in resumable blocks without contributor partitions."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

# Resolve repository modules for direct invocation from any working directory.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from batch_selection import BLOCK_SIZE, read_cohort, row_blocks

DEFAULT_CONFIG = ROOT / "evaluation" / "configs" / "fork_pilot.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--start-at", type=int, default=1)
    parser.add_argument("--stop-at", type=int)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true")
    mode.add_argument("--preflight-only", action="store_true")
    mode.add_argument("--run", action="store_true")
    args = parser.parse_args()
    config_path = args.config if args.config.is_absolute() else ROOT / args.config
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        dataset = ROOT / config["dataset"]
        rows = read_cohort(dataset)
        stop = len(rows) if args.stop_at is None else args.stop_at
        blocks = row_blocks(len(rows), args.start_at, stop)
        plan = [{"evaluation_id": f"eval-cohort-{first:04d}-{first + count - 1:04d}",
                 "start_at": first, "limit": count}
                for first, count in blocks]
        if args.list:
            print(json.dumps({"dataset_rows": len(rows), "selected_rows": stop - args.start_at + 1,
                              "blocks": plan}, indent=2))
            return 0
        for block in plan:
            command = [sys.executable, "-m", "evaluation.fork_pipeline",
                       "--config", str(config_path), "--batch-id", block["evaluation_id"],
                       "--start-at", str(block["start_at"]), "--limit", str(block["limit"])]
            command.append("--preflight" if args.preflight_only else "--watch")
            if args.run:
                command.append("--require-all-arms")
            print(f"Cohort rows {block['start_at']}-{block['start_at'] + block['limit'] - 1}", flush=True)
            result = subprocess.run(command, cwd=ROOT, check=False)
            if result.returncode:
                print(f"Stopped at {block['evaluation_id']} with exit code {result.returncode}; "
                      "rerun the same command to resume that block.", file=sys.stderr)
                return result.returncode
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(2, f"Cohort evaluation rejected: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
