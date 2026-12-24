"""Additional Rust and K1 comparisons for visibility, reset and selected locations."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_visibility import WORK, host, verify, fixed
from reference_visibility import (
    case,
    record,
    red,
    PROFILES,
    compare,
    HIDE,
    RESET,
    DOT,
    TOGGLE,
    OLD,
    NEW,
    DEL,
    SOURCE,
)


def more():
    for i, prefix in enumerate(["", "  ", "ä", "月 ", "👩‍💻 ", "e\u0301 ", "🌙🌙 ", "a:b "]):
        yield case(
            f"prefix-{i}", DOT, HIDE, accept="Enter", body=f"first\n{prefix}foo.bar\nfoo_bar\n"
        )
    for i, path in enumerate(
        [
            ".file.txt",
            "lib/.more.txt",
            ".hidden/sub/blue.txt",
            "dir/.more/.data.txt",
            ".bare/excluded.txt",
            ".github/info.txt",
            "src/.file.txt",
            "a/.dir/c/d.txt",
        ]
    ):
        yield case(f"path-{i}", HIDE, DOT, RESET, path=path)
    for i, token in enumerate(["a.b", "a*b", "a+b", "a[b]", "a?b", "a|b", "[", "(abc)"]):
        yield case(
            f"query-{i}",
            HIDE,
            token,
            TOGGLE,
            RESET,
            body=f"before {token}\naaaab\nabc\n",
            extra={SOURCE: "000\n", ".ignore": "red/\n*.lua\n.ignore\n"},
        )
    yield case("repeated", HIDE, HIDE, HIDE, DOT)
    yield case("double-reset", HIDE, DOT, RESET, RESET)
    yield case("edit-hidden", HIDE, "foo.", TOGGLE, "bar", DEL)
    yield case("clear", HIDE, "f", DEL, RESET, extra={SOURCE: "amber\n"})
    yield case("case-sensitive", "Foo.bar", HIDE, accept="Enter")
    yield case("history", OLD, HIDE, OLD, NEW, entries=[DOT, "["])
    yield case("stored-empty", HIDE, initial_hidden=True, initial=False)
    yield case("visible-again", DOT, TOGGLE, HIDE, RESET, accept="Enter", path="lib/visible.txt")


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
        print(m, len(actual), "additional visibility comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
