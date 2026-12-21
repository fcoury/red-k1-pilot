"""One scored run, retaining all warmups and measured samples."""

import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import WORK, oracle, sha
from check import executable, snapshot
from freeze import fixed
from cases import typing_workload, replay_workload
from harness import commitment, compare, replay
from model import model


def summary(values):
    if len(values) != 120:
        raise ValueError("expected 120 samples")
    samples = values[20:]
    p95 = sorted(samples)[94]
    if not p95:
        raise ValueError("p95 below clock resolution")
    return {
        "warmup_ns": values[:20],
        "samples_ns": samples,
        "median_ns": statistics.median(samples),
        "p95_ns": p95,
    }


def measure():
    receipt = fixed()
    verified = json.loads((WORK / "verified.json").read_bytes())
    if snapshot() != verified["sources"]:
        raise RuntimeError("source changed since final verification")
    results = {}
    for name, steps in (("typing", typing_workload()), ("replay", replay_workload())):
        expected = model(steps, 1)
        if commitment(name, steps, expected, 1) != receipt[name]:
            raise ValueError(f"changed {name} workload")
        for language, binary, expected_hash in [
            ("rust", oracle("release"), verified["oracles"]["release"]),
            ("k1", executable("release"), verified["builds"]["release"]["sha256"]),
        ]:
            if sha(binary.read_bytes()) != expected_hash:
                raise RuntimeError(f"{language} binary changed")
            rows, stats = replay(binary, steps, 1)
            compare(expected, rows)
            report = results.setdefault(language, {"sha256": expected_hash})
            if name == "typing":
                # Inspection after commit, then one undo and another inspection.
                committed = rows[-3]
                if (
                    len(committed[2]) != 1
                    or committed[2][0][-1] != 1
                    or len(committed[3]) != 1024
                    or rows[-1][3]
                ):
                    raise ValueError("typing did not coalesce or undo cleanly")
            else:
                for op, key in ((4, "undo"), (5, "redo")):
                    report[key] = summary(
                        [s[0] for a, s in zip(steps, stats, strict=True) if a[0] == op]
                    )
                if rows[-1][0][10] != 16:
                    raise ValueError("capacity did not prune")
                print(
                    language, "undo/redo p95 ns", report["undo"]["p95_ns"], report["redo"]["p95_ns"]
                )
            if language == "k1":
                peak = max(s[1] for s in stats)
                if not peak:
                    raise ValueError("missing allocation data")
                report[name + "_peak_bytes"] = peak
                print(name, "peak history bytes", peak)
    candidate = results["k1"]
    results["gates"] = {
        "typing": candidate["typing_peak_bytes"] <= 16 * 1024,
        "pruned": candidate["replay_peak_bytes"] <= 64 * 1024,
        "undo": candidate["undo"]["p95_ns"] < 1000000,
        "redo": candidate["redo"]["p95_ns"] < 1000000,
    }
    results["passed"] = all(results["gates"].values())
    (WORK / "measurement.json").write_text(json.dumps(results, indent=2) + "\n")
    if not results["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    measure()
