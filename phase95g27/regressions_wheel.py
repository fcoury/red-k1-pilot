"""Additional comparisons for wheel distance, layout and activation after scrolling."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_wheel import WORK, host, verify, fixed
from reference_wheel import (
    record,
    red,
    PROFILES,
    compare,
    case,
    click,
    wheel,
    pair,
    DOT,
    F4,
    TOGGLE,
    EXPORT,
)


def more():
    for i, (w, h) in enumerate(
        [(48, 10), (60, 19), (64, 22), (65, 16), (76, 13), (90, 25), (101, 32), (148, 28)]
    ):
        yield case(f"width-{i}", wheel(column=min(64, w), row=h - 3), pair(2), width=w, height=h)
    for i, modifier in enumerate([4, 8, 12, 16, 20, 24, 28, 0]):
        yield case(
            f"modifier-{i}",
            wheel(modifier=modifier, suffix="m" if i % 2 else "M"),
            wheel(False, modifier=modifier),
            light=i % 2 == 1,
        )
    for i, (distance, margin) in enumerate(
        [(0, 0), (1, 0), (1, 9), (2, 4), (7, 1), (21, 10), (65, 4000), (2147483647, 0)]
    ):
        yield case(
            f"step-{i}", wheel(repeat=2), wheel(False), "Enter", lines=distance, margin=margin
        )
    yield case("same-result", [click(9), wheel(), click(6)])
    yield case("same-cell", [click(9), wheel(), click(9)])
    yield case("cross-page", "PageDown", wheel(False), "PageUp", wheel())
    yield case("hidden", wheel(), pair(4), before=[F4])
    yield case("grow", "G", "resize-120-39", wheel(False), count=32)
    yield case("one-extra", wheel(), wheel(), wheel(False), count=22)
    yield case("split-below", wheel(repeat=2), pair(5), both=True, dismiss="C-s")
    yield case("single", wheel(), body="foo.bar\n")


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
        print(m, len(actual), "extra wheel comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
