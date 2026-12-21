"""Supplementary lifetime test, independent from the frozen histories and timing run."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK
from check import executable
from freeze import oracle
from cases import edit, op, reset
from harness import compare, replay
from model import model


def events():
    # Hold all eight versions of the same large text. Releasing seven of them
    # cannot invalidate the last one. Tiny edits near a CRLF are then reversed
    # repeatedly to expose leaked chunks or stale line summaries.
    data = ("a" * 2047 + "\r\n👋e\u0301") * 64
    actions = [reset(data)] + [op(4, i) for i in range(8)]
    actions += [edit(0, len(data), "short"), op(3)]
    actions += [op(6, i) for i in range(7)]
    actions += [op(5, 7), op(6, 7), op(9), reset(data)]
    for _ in range(300):
        actions.extend([edit(2048, 2048, "x"), op(7, 1, 1), edit(2048, 2049), op(8, 2048)])
    actions.extend([op(9), reset(), op(9)])
    return actions


def main():
    actions = events()
    expected = model(actions, 1)
    reference, _ = replay(oracle("release"), actions, 1)
    compare(expected, reference)
    record = {}
    for mode in ("debug", "release", "sanitize", "asan"):
        rows, stats = replay(executable(mode), actions, 1)
        compare(expected, rows)
        live = stats[0][2]
        if any(stats[i][2] != live for i in range(1, 9)):
            raise AssertionError("snapshot capture copied payload storage")
        before = stats[18][2]
        after = stats[19][2]
        if before - after != live or stats[-1][2] != 0:
            raise AssertionError("unexpected retained payload after final release")
        record[mode] = {
            "steps": len(rows),
            "live_capacity": live,
            "with_eight_snapshots": stats[8][2],
            "before_last_release": before,
            "after_last_release": after,
            "after_restore_cycles": stats[-3][2],
            "after_reset": stats[-1][2],
            "peak_index_bytes": max(s[1] for s in stats),
        }
        print(mode, record[mode], flush=True)
    (WORK / "lifetime.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    main()
