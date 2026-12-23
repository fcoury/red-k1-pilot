"""Supplementary Rust/K1 comparisons for hit testing, timing, scrolling and focus."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_click import WORK, host, verify, fixed
from reference_click import (
    record,
    red,
    PROFILES,
    compare,
    case,
    click,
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
        yield case(f"width-{i}", pair(3, 1, min(64, w)), width=w, height=h)
    for i, prefix in enumerate(["", "   ", "é ", "月 ", "e\u0301 ", "a:b ", "€ ", "界é "]):
        yield case(
            f"prefix-{i}", pair(2), body="line\n" + prefix + DOT + "\n  " + prefix + DOT + "\n"
        )
    for i, button in enumerate([4, 8, 16, 28]):
        yield case(f"modifier-{i}", pair(4, button=button))
    yield case("same-id", [click(3), b"k", click(3)])
    yield case("row-not-cell", [click(4), b"\x06", click(4)], count=38)
    yield case("below-last", click(9), count=4)
    # Rust blurs the panel on a status-line press. Refocus a real row before q.
    yield case("footer", click(22), click(3))
    yield case("right-end", pair(21, 63), count=24)
    yield case("down-page", "PageDown", pair(6), count=66)
    yield case("top-again", "G", "g", pair(2), count=51)
    yield case("press-only", [click(3, release=False)] * 2)
    yield case("empty", pair(4), query="")
    yield case("miss", pair(3), body="nothing here\n")
    yield case(
        "literal", pair(2), before=[TOGGLE], grant=True, body="foo.bar\nfooXbar\n  foo.bar\n"
    )
    yield case("split-right", pair(4), both=True, dismiss="C-v", width=140, dirty=True)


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
        print(m, len(actual), "extra mouse comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
