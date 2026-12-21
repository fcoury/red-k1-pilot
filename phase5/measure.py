"""Record one 501-key trial and retain observations outside the comparison surface."""

import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK
from cases import workload
from harness import replay, commitments, compare, sha
from check import executable, fixed, snapshot
from freeze import oracle


def summarize(times):
    data = times[20:]
    rank = (95 * len(data) + 99) // 100
    p95 = sorted(data)[rank - 1]
    if not p95:
        raise RuntimeError("insufficient timer resolution")
    return {
        "warmup_ns": times[:20],
        "samples_ns": data,
        "p95_ns": p95,
        "median_ns": statistics.median(data),
    }


def main():
    receipt = fixed()
    verified = json.loads((WORK / "verified-65.json").read_bytes())
    if snapshot() != verified["sources"]:
        raise RuntimeError("source drift")
    cases = workload()
    reference = None
    stats = {}
    for name, binary, expected in [
        ("rust", oracle("release"), verified["oracles"]["release"]),
        ("k1", executable("release"), verified["builds"]["release"]["sha256"]),
    ]:
        if sha(binary.read_bytes()) != expected:
            raise RuntimeError("executable drift")
        rows = replay(binary, cases, rust=name == "rust")
        if reference is None:
            reference = rows
        compare(reference, rows)
        if commitments(cases, rows) != receipt["workload"]:
            raise RuntimeError("workload drift")
        states = rows[0][1]
        times = [ns for _, ns in states]
        if len(times) != 502:
            raise ValueError("missing timing samples")
        insert = states[258][0]
        if insert["nodes"] != 1 or insert["active"] or insert["text"] != "a" * 256 + cases[0][2]:
            raise ValueError("failed to group typing")
        for state, _ in states[259:500]:
            if (
                state["nodes"] != 1
                or state["revision"] != insert["revision"]
                or state["text"] != insert["text"]
            ):
                raise ValueError("motion changed history")
        if states[500][0]["text"] != cases[0][2] or states[501][0]["text"] != insert["text"]:
            raise ValueError("failed single-step undo/redo")
        stats[name] = {
            "sha256": expected,
            "insert": summarize(times[2:258]),
            "motion": summarize(times[260:500]),
            "other_ns": {
                "enter": times[1],
                "escape": times[258],
                "home": times[259],
                "undo": times[500],
                "redo": times[501],
            },
        }
        print(
            name,
            "insert",
            stats[name]["insert"]["p95_ns"],
            "motion",
            stats[name]["motion"]["p95_ns"],
            "ns",
        )
    stats["passed"] = all(stats["k1"][kind]["p95_ns"] < 1000000 for kind in ("insert", "motion"))
    (WORK / "measurement.json").write_text(json.dumps(stats, indent=2) + "\n")
    if not stats["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
