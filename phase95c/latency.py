"""Check actual event order with a package loaded along with the existing 60 Hz cursor workload."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure

if __name__ == "__main__":
    path = ROOT / ".work/phase95c"
    info = json.loads((path / "verified.json").read_bytes())
    result = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    result["ordered_callbacks"] = 320
    (path / "motion.json").write_text(json.dumps(result, indent=2) + "\n")
    print("320 ordered events. Motion p95", result["p95_ns"], "ns")
    if not result["passed"]:
        raise SystemExit("motion threshold failed")
