"""Extra project panel activations on both terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_activate import WORK, host, verify, fixed
from reference_activate import record, red, PROFILES, compare, case, DOT, F4, TOGGLE, EXPORT


def more():
    for n, prefix in enumerate(["", "   ", "é ", "月 ", "e\u0301 ", "a:b ", "€ ", "界é "]):
        yield case(
            f"prefix-{n}", "Enter", "j", "Enter", body=prefix + DOT + "\n " + DOT + " second\n"
        )
    for i, (w, h) in enumerate(
        [(48, 10), (60, 19), (64, 22), (65, 16), (76, 13), (90, 25), (101, 32), (148, 28)]
    ):
        yield case(f"view-{i}", "G", "Enter", "k", "Enter", width=w, height=h, count=10)
    for i, steps in enumerate(
        [
            ["Down", "Enter", "Up", "Enter"],
            ["G", "k", "Enter", "g", "Enter"],
            ["Enter", "Down", "Enter"],
            ["k", "Enter", "G", "Enter"],
            ["j", "j", "Enter"],
            ["Down", "Enter", "resize-112-22", "j", "Enter"],
            ["G", "Enter", "resize-116-26", "g", "Enter"],
            ["Enter", "Enter", "Enter"],
        ]
    ):
        yield case(f"movement-{i}", *steps, count=8)
    yield case("re-export", "Enter", after=["x", EXPORT], body="foo.bar\n  foo.barx\n")
    yield case("again", "Enter", "j", "Enter", after=["Down", EXPORT])
    yield case(
        "change-mode", "Down", "Enter", after=[TOGGLE], grant=True, body="foo.bar\nfooXbar\n"
    )
    yield case("hide-selected", "j", "Enter", before=["Down", F4])
    yield case("distinct-mark", "G", "Enter", before=["Down", "Down"], after=[F4])
    yield case("restored", "Down", "Enter", after=["x", "BSpace", F4])
    yield case("dirty-late", "Enter", "G", "Enter", dirty=True, light=True, dismiss="C-c")
    yield case("changed-empty", "Enter", after=["x", EXPORT])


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
        print(m, len(actual), "extra activation comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
