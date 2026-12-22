"""Run the existing highlighted PTY workload on the scored document host."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure

if __name__ == "__main__":
    work = ROOT / ".work/phase95"
    info = json.loads((work / "verified.json").read_bytes())
    result = measure(info["host"])
    (work / "motion.json").write_text(json.dumps(result, indent=2) + "\n")
    print("p95", result["p95_ns"], "ns")
    if not result["passed"]:
        raise SystemExit("motion limit exceeded")
