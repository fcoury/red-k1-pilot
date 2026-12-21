"""Separate stress test for repeated checkpoint ownership and branch compaction."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import PROFILES, WORK, oracle
from check import executable
from cases import op, reset, edit, begin, commit, mark
from harness import compare, replay
from model import model


def actions():
    steps = []
    for i in range(128):
        start = "a" * 2047 + "\rX\n👋"
        steps.extend(
            [
                reset(start, 2),
                mark(0, 2047, 0),
                mark(1, 2048),
                begin(i, 3, 1),
                edit(2048, 2049),
                edit(2048, 2048, "!"),
                op(13, 1, 1),
                op(11),
                edit(0, 0, "x"),
                commit(1, 1),
                op(8),
                op(4),
                op(12),
                op(14),
                op(4),
                begin(2),
                edit(0, 1, "💡"),
                commit(1),
                op(4),
                op(6),
                op(5),
                op(11),
                op(9, 1),
                op(12),
                op(7),
                op(4),
                op(5),
                op(14),
                op(15),
                reset(),
            ]
        )
    return steps


def main():
    steps = actions()
    expected = model(steps, 1)
    results = {}
    programs = {f"rust-{p}": oracle(p) for p in PROFILES}
    programs.update({m: executable(m) for m in ("debug", "release", "sanitize", "asan")})
    for label, binary in programs.items():
        rows, stats = replay(binary, steps, 1)
        compare(expected, rows)
        if any(sample[1] for step, sample in zip(steps, stats, strict=True) if step[0] == 0):
            raise ValueError(f"{label} retained history after reset")
        results[label] = {"steps": len(steps), "cycles": 128, "resets": 256, "failures": 0}
        if not label.startswith("rust-"):
            peaks = [max(x[1] for x in stats[i : i + 30]) for i in range(0, len(stats), 30)]
            if len(set(peaks)) != 1:
                raise ValueError(f"history grew between cycles: {peaks}")
            results[label]["dynamic_history_peak_bytes"] = peaks[0]
        print(label, results[label], flush=True)
    (WORK / "lifetime.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
