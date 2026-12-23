"""Compare additional history boundaries, editing, result order and nonconsecutive repeats."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_recall import WORK, host, verify, fixed
from cases_recall import WORD, case, OLD, NEW, DEL
from reference_recall import record, red, PROFILES, compare


def more():
    for i, token in enumerate(["violet", "café", "画", "🍄", "Θ", "q77", "peach", "a\u0301"]):
        yield case(
            f"query-{i}",
            token,
            OLD,
            NEW,
            entries=[WORD],
            body=f"one {token}\n   {WORD}\n",
            accept="Enter",
            light=i % 2 == 0,
        )
    for i, steps in enumerate(
        [
            [OLD, NEW, OLD],
            [OLD, OLD, NEW, OLD],
            [OLD, OLD, OLD, NEW],
            [OLD, NEW, NEW, OLD],
            ["z", OLD, NEW, OLD],
            [OLD, DEL, OLD],
            [OLD, "x", OLD],
            ["abc", OLD, OLD, NEW, NEW, OLD],
            [OLD, "z", DEL, OLD],
            [OLD, OLD, DEL, OLD],
        ]
    ):
        yield case(
            f"navigate-{i}", *steps, accept=["Enter", "C-s", "C-v", "Escape"][i % 4], both=True
        )
    for i, key in enumerate(("Enter", "C-s", "C-v", "Escape")):
        yield case(
            f"row-{i}", OLD, "Down", both=True, accept=key, body="a " + WORD + "\n🌙 " + WORD + "\n"
        )
    yield case("adjacent", OLD, OLD, OLD, entries=["opens", WORD, WORD], accept="Enter")
    yield case("detached-draft", OLD, DEL, "9", NEW)
    yield case("no-match", "no888", OLD, NEW)
    yield case("case", "Cobalt", OLD, NEW)
    yield case("escape", OLD, OLD, NEW, accept="C-c")
    yield case("draft-zero", OLD, NEW, OLD, NEW, entries=["start"])
    yield case("cutoff", OLD, accept="Enter", entries=[f"term{i}" for i in range(99)] + [WORD])
    yield case("new-at-limit", WORD, accept="Enter", entries=[f"term{i}" for i in range(100)])
    yield case("literal", "x", OLD, NEW, OLD, entries=["^start$"], accept="Enter")
    yield case("shared", OLD, entries=["amber"], accept="Enter")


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
        print(m, len(actual), "extra selection comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
