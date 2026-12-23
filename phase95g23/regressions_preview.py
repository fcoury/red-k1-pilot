"""Exercise more selection, resize, history and edit sequences in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_preview import WORK, host, verify, fixed
from cases_preview import sample, ALT, F4, DOT, TOGGLE, NEXT, PREV, OLD, NEW, DEL
from reference_preview import record, red, PROFILES, compare


def more():
    for i, n in enumerate([1, 2, 5, 6, 7, 12, 13, 14, 24]):
        yield sample(f"count-{n}", DOT, "Down", ALT, F4, count=n, light=i % 2 == 0)
    for i, steps in enumerate(
        [
            [NEXT, ALT, NEXT, F4],
            [ALT, NEXT, "Up", F4],
            [NEXT, NEXT, ALT, PREV],
            [ALT, "C-d", "C-u", F4],
            ["C-d", F4, "C-d", ALT],
            [NEXT, "Up", "Up", F4, NEXT],
            [ALT, NEXT, PREV, F4],
            [ALT, NEXT, NEXT, "Up", ALT, F4],
        ]
    ):
        yield sample(f"page-{i}", DOT, *steps, count=29)
    for i, (w, h) in enumerate([(60, 20), (79, 28), (80, 20), (99, 24), (100, 20), (112, 30)]):
        yield sample(
            f"viewport-{i}", DOT, f"resize-{w}-{h}", NEXT, ALT, "Up", F4, count=26, both=True
        )
    for i, key in enumerate(["Enter", "Escape", "C-s", "C-v"]):
        yield sample(f"select-{i}", DOT, "Down", F4, "Down", ALT, accept=key, both=True)
    yield sample("retype", DOT, F4, DEL, "r", ALT)
    yield sample("literal", DOT, TOGGLE, ALT, TOGGLE, F4, grant=True)
    yield sample("history-edit", OLD, F4, "x", OLD, NEW, ALT, entries=[DOT])
    yield sample("before-paste", F4, "hello", ALT, body="v01 hello\nv02 hello\n")
    yield sample("replace-history", "old", ALT, OLD, F4, NEW, entries=[DOT])


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    first = None
    results = {}
    for m in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (red(m[5:]), None) if m.startswith("rust-") else (host.program(m), host.worker(m))
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(pool.map(lambda c: record(exe, c, vm), more()))
        if first is None:
            first = actual
        compare(first, actual)
        results[m] = [r["name"] for r in actual]
        print(m, len(actual), "extra preview comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
