"""Interleave the verified G.6 and G.7 release pairs on the ordinary motion workload."""

import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g7"
sys.path.insert(0, str(ROOT / "phase9"))
import motion

if __name__ == "__main__":
    prior = json.loads((ROOT / "reports/phase-9.5-g-6/verified.json").read_bytes())
    current = json.loads((WORK / "verified.json").read_bytes())
    release = motion.WORK
    results = []
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        previous = Path(d)
        (previous / "release").mkdir()
        for suffix, name in (("editor", "red-k1"), ("worker", "red-k1-plugins")):
            shutil.copy2(WORK / f"phase-9.5-g-6-{suffix}", previous / "release" / name)
        for phase in (6, 7, 7, 6):
            motion.WORK = previous if phase == 6 else release
            try:
                stats = motion.measure(
                    (prior if phase == 6 else current)["host"],
                    listen=True,
                    package=ROOT / "examples/packages/visits",
                )
            finally:
                motion.WORK = release
            print(phase, stats["median_ns"], stats["p95_ns"], stats["passed"], flush=True)
            results.append(dict(phase=phase, **stats))
    (WORK / "compare-motion.json").write_text(json.dumps(results, indent=2) + "\n")
