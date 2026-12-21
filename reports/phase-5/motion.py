"""Bound motion time with an independent clock when single events approach one timer tick."""

import json
from pathlib import Path
import sys
from time import perf_counter_ns

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "phase5"))
from check import executable, snapshot
from freeze import fixed, oracle
from harness import compare, invoke, pack, parse_k1, replay, sha


def main():
    fixed()
    verified = json.loads((HERE / "verified.json").read_bytes())
    k1 = executable("release")
    red = oracle("release")
    if snapshot() != verified["sources"]:
        raise RuntimeError("source drift")
    keys = "lh" * 2048
    cases = [("horizontal", 0, "abc def " * 64 + "\n", keys)]
    data = pack(cases)
    start = perf_counter_ns()
    raw = invoke(k1, data)
    elapsed = perf_counter_ns() - start
    observed = parse_k1(raw, cases)
    compare(replay(red, cases, rust=True), observed)
    # If the 95th percentile costs t, at least n - rank + 1 presses cost
    # at least t. All dispatches are synchronous within this wall interval.
    rank = (95 * len(keys) + 99) // 100
    tail = len(keys) - rank + 1
    print(
        json.dumps(
            {
                "presses": len(keys),
                "matched_states": len(observed[0][1]),
                "wall_ns": elapsed,
                "rank": rank,
                "tail_count": tail,
                "p95_ceiling_ns": (elapsed + tail - 1) // tail,
                "k1_sha256": sha(k1.read_bytes()),
                "red_sha256": sha(red.read_bytes()),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
