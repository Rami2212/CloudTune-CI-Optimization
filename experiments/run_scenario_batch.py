"""Run twenty controlled CI scenarios, including sixteen synthetic mechanism replays."""

# Resolve shared modules for direct invocation from any working directory.
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[2]))
import scripts as _script_paths

from run_pattern_batch import main
from scenario_experiments import ScenarioBatch

if __name__ == "__main__":
    raise SystemExit(main(ScenarioBatch, "scenario-three-runs-v1", __doc__))
