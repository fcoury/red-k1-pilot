"""Run Phase D's real 1,000-row picker and the ordinary motion benchmark on G.1."""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g"
sys.path.insert(0, str(ROOT / "phase95d"))
from latency import measure, picker


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["picker"] = picker()
    print("Editor p95", stats["p95_ns"], "ns. Picker p95", stats["picker"]["p95_ns"], "ns")
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    if not stats["passed"] or stats["picker"]["p95_ns"] >= 16_000_000:
        raise SystemExit("latency threshold failed")
