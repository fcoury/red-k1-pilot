"""Ordered follow-up checks for mixed toggle sequences and target byte columns."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_combined import WORK, host, verify, fixed
from reference_combined import (
    case,
    record,
    red,
    PROFILES,
    compare,
    COMBINE,
    IGNORE,
    HIDE,
    TOGGLE,
    RESET,
    DOT,
    OLD,
    NEW,
    DEL,
    RULES,
)


def more():
    for i, prefix in enumerate(["", "  ", "ä", "月 ", "👩‍💻 ", "e\u0301 ", "🌙🌙 ", "a:b "]):
        yield case(
            f"column-{i}",
            DOT,
            COMBINE,
            accept="Enter",
            body=f"first\n{prefix}foo.bar\nfoo_bar\n",
            initial_ignored=True,
        )
    for i, path in enumerate(
        [
            ".git/object.txt",
            ".bare/item.txt",
            "dir/.d/.f.txt",
            ".file.txt",
            "cache/brush.txt",
            "lib/.old.txt",
            ".out/temp/entry.txt",
            "release/雪.txt",
        ]
    ):
        yield case(f"file-{i}", COMBINE, DOT, COMBINE, path=path)
    for i, steps in enumerate(
        [
            (HIDE, COMBINE),
            (COMBINE, HIDE),
            (IGNORE, COMBINE),
            (COMBINE, IGNORE),
            (RESET, COMBINE),
            (COMBINE, RESET),
            (TOGGLE, COMBINE),
            (COMBINE, TOGGLE),
        ]
    ):
        yield case(f"order-{i}", DOT, *steps, initial_hidden=True, initial_ignored=False)
    yield case("repeated", COMBINE, COMBINE, COMBINE, DOT)
    yield case(
        "literal-ignored", DOT, COMBINE, TOGGLE, COMBINE, initial=False, initial_ignored=True
    )
    yield case("edited", "foo.", COMBINE, "bar", DEL, COMBINE)
    yield case(
        "hidden-and-ignored", DOT, COMBINE, COMBINE, initial_hidden=True, initial_ignored=True
    )
    yield case("smart", "Foo.bar", COMBINE, accept="Enter")
    yield case("recall", OLD, COMBINE, OLD, NEW, entries=["^ Fooxbar", "["])
    yield case("preview", DOT, "F4", COMBINE, "F4", RESET)
    yield case(
        "ordinary",
        DOT,
        COMBINE,
        COMBINE,
        accept="Enter",
        path="lib/view.txt",
        extra={".ignore": RULES},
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
        print(m, len(actual), "additional Ctrl-E comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
