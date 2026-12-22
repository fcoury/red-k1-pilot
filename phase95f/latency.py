"""Measure real motion frames and notifications with an unresponsive conversation."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95f"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def local_agent(root):
    return ROOT / "examples/agent/provider.py"


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    for name, setup in [("motion", None), ("agent", local_agent)]:
        stats = measure(
            info["host"], listen=True, package=ROOT / "examples/packages/visits", agent=setup
        )
        stats["ordered_callbacks"] = 320
        stats["active_turn"] = setup is not None
        (WORK / (name + ".json")).write_text(json.dumps(stats, indent=2) + "\n")
        print(name, "median", stats["median_ns"], "p95", stats["p95_ns"], "ns", flush=True)
        if not stats["passed"]:
            raise SystemExit("motion threshold failed")
