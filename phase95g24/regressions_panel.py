"""Additional panel positions, heights, byte columns, query replacements and focus sequences."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panel import WORK, host, verify, fixed
from reference_panel import record, red, PROFILES, compare, example, DOT, F4, TOGGLE, EXPORT


def more():
    for i, prefix in enumerate(["", "   ", "é ", "月 ", "e\u0301 ", "🌙🌙 ", "a:b ", "☀️ "]):
        yield example(f"prefix-{i}", "G", "g", body="head\n" + prefix + DOT + "\nxx " + DOT + "\n")
    for i, (w, h) in enumerate(
        [(48, 10), (60, 19), (64, 22), (65, 16), (76, 13), (90, 25), (101, 32), (148, 28)]
    ):
        yield example(f"view-{i}", "j", "G", "k", "g", width=w, height=h, count=35)
    for i, steps in enumerate(
        [
            ["C-f", "C-f", "C-b"],
            ["PageDown", "k", "PageUp"],
            ["G", "PageUp", "g"],
            ["Down", "Up", "Up"],
            ["k", "j", "Down"],
            ["G", "resize-90-15", "j"],
            ["resize-111-30", "PageDown", "G"],
            ["PageDown", "resize-110-29", "g"],
        ]
    ):
        yield example(f"movement-{i}", *steps, count=33, width=96)
    yield example("replace-valid", "Down", after=["x", EXPORT], body="foo.bar\nfoo.barx\n")
    yield example("again", "j", after=["Down", EXPORT])
    yield example("change-mode", "Down", after=[TOGGLE], grant=True, body="foo.bar\nfooXbar\n")
    yield example("query-without-preview", before=[F4], navigate=False)
    yield example("dirty-source", "Escape", "j", "C-w w", "j", width=124, dirty=True)
    yield example("light-ends", "G", "g", light=True, count=33)
    yield example("in-place", "j", before=["Down"], navigate=True)
    yield example(
        "reset-row", "j", before=["Down", "Down"], after=[EXPORT], both=True, navigate=True
    )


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
        print(m, len(actual), "extra panel comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
