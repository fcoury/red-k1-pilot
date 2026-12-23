"""Extra real terminal comparisons across syntax, case, offsets and navigation."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_literal import WORK, host, verify, fixed
from cases_literal import example, DOT, TOGGLE, OLD, NEW
from reference_literal import record, red, PROFILES, compare


def more():
    for i, token in enumerate(
        [
            "a.b",
            "a*b",
            "a+b",
            "a?b",
            "a[b]",
            "a|b",
            "(abc)",
            "^stem",
            "end$",
            r"\d+",
            r"\n",
            r"\b",
            "{3}",
            "[",
            "(",
            "x{2}",
            "[a-z]",
        ]
    ):
        c = example(f"pattern-{i}", token, TOGGLE, body=f"pre {token}\naaaaaab\nABC\nstem\nend\n")
        c["files"][".ignore"] += "src/\n"
        # Red's special forbidden-LF message is checked separately in review_literal.
        if token == r"\n":
            c["steps"] = [TOGGLE, token]
        yield c
    for i, prefix in enumerate(["", "  ", "ä", "月 ", "👩‍💻 ", "e\u0301 ", "🌙🌙 "]):
        yield example(
            f"prefix-{i}", DOT, TOGGLE, accept="Enter", body=f"first\n{prefix}foo.bar\nfoo_bar\n"
        )
    for i, accept in enumerate(["Enter", "Escape", "C-s", "C-v"]):
        yield example(f"return-{i}", DOT, TOGGLE, TOGGLE, "Down", both=True, accept=accept)
    yield example("clamp", OLD, TOGGLE, OLD, NEW, entries=[DOT])
    yield example("restore-history", OLD, TOGGLE, initial=False, entries=[DOT])
    yield example("reset", DOT, "Down", "Down", TOGGLE, accept="Enter")
    yield example("new-query", TOGGLE, "foo", TOGGLE, ".bar", accept="Enter")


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
        print(m, len(actual), "additional literal comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
