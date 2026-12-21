"""Reviewer findings are separate from the frozen cases and timing workload."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK, PROFILES
from check import executable
from freeze import oracle
from cases import reset, edit, op, MAX
from model import model
from measure import summarize
from harness import replay, compare


def seams():
    for length, edge in [(2049, 1024), (4096, 2048), (8192, 2048)]:
        for side, at, changed in [
            ("left", edge - 1, edge),
            ("right", edge, min(length - edge, 2048)),
        ]:
            yield f"{side}-{length}", "a" * length, at, at + 1, "X", changed
    large = "a" * 8192
    joined = "a" * 2047 + "\r" + "X" * 2048 + "\n" + "a" * 4095
    yield "insert", large, 2048, 2048, "X", 1
    yield "delete", large, 2048, 4096, "", 0
    yield "replace", large, 2048, 4096, "X", 1
    yield "join-both", joined, 2048, 4096, "", 4096
    yield "join-through-payload", joined, 2048, 4096, "\n\r", 4098
    yield "join-left", "a" * 2047 + "\rX\n" + "a" * 6142, 2048, 2049, "", 4095
    yield "join-right", "a" * 2046 + "\rX\n" + "a" * 6143, 2047, 2048, "", 4095


def main():
    synthetic = summarize(list(range(1, 121)))
    if (
        synthetic["warmup_ns"] != list(range(1, 21))
        or synthetic["samples_ns"] != list(range(21, 121))
        or synthetic["p95_ns"] != 115
    ):
        raise AssertionError("warmups were dropped or included in p95")
    report = {"synthetic_p95": 115, "seams": {}}
    for name, text, start, end, insert, expected in seams():
        steps = [
            reset(text),
            op(4),
            edit(start, end, insert),
            op(9),
            op(8, start),
            op(7, 0, MAX),
            op(5),
        ]
        truth = model(steps, 1)
        for profile in PROFILES:
            compare(truth, replay(oracle(profile), steps, 1)[0])
        for mode in ("debug", "release", "sanitize", "asan"):
            rows, stats = replay(executable(mode), steps, 1)
            compare(truth, rows)
            if stats[2][3] != expected or stats[2][2] != len(text.encode()) + expected:
                raise AssertionError(f"{name}/{mode}: wrong storage or reindex count: {stats[2]}")
        report["seams"][name] = {"reindexed": expected, "retained": stats[2][2]}
    print(len(report["seams"]), "seam histories and warmup accounting passed")
    (WORK / "regressions.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
