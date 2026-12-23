"""Compare crossed callbacks and additional rendering journeys on the two real editors."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_scopes import WORK, host, fixed, verify, require
from reference_scopes import (
    PROFILES,
    red,
    compare,
    record,
    opened,
    frame,
    divide,
    request,
    requests,
    document,
    respond,
    perform,
    wait,
    rows,
)
from cases_scopes import FIRST, OTHER, case, sym


def more():
    for i, kind in enumerate((1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 22, 23, 24, 26)):
        c = case(f"kind-{kind}", light=i % 2 == 0)
        c["symbols"][OTHER] = [sym("Outline", kind=kind)]
        yield c
    for axis in ("split", "vsplit"):
        yield case(axis + "-boundary", axis, ["2j8l", "h", "l", "2j", "l"])
        yield case(axis + "-shared-close", axis, ["8j", "focus", "2j8l", ":close"], same=True)
        yield case(axis + "-repeat", axis, ["focus", "8j", "focus", "5j9l", "focus"])
        yield case(axis + "-file", axis, ["8j"], options="show_directory=false")
        yield case(axis + "-dirs", axis, ["2j9l"], options="show_file=false")
        yield case(axis + "-same-names", axis, ["2j9l"], other=("X", "X", "X", "X", "X"))
        yield case(axis + "-colon", axis, ["2j9l", "focus"], other=("a::b", "c:d", "e:f", "g", "h"))
    yield case("long", steps=["2j8l"], other=("ABCDE" * 8, "YZ" * 11, "f" * 35, "g", "h"))
    yield case("marker", steps=["2j9l"], width=50, options='truncate_marker="..."')
    yield case("custom", steps=["2j9l"], options='separator="→"')


def crossed(exe, vm, axis, first):
    name = axis + ("-first" if first == FIRST else "-second")
    c = case(name, axis)
    with opened(exe, c, vm) as (root, run):
        request(root, run, 1, FIRST)
        divide(run, c)

        def pending():
            return [document(root, c, r) for r in requests(root)]

        wait(run, lambda s: set(pending()) == {FIRST, OTHER})
        time.sleep(0.23)
        current = pending()
        frames = [frame(run, c)]
        for path in (first, OTHER if first == FIRST else FIRST):
            for n, item in enumerate(current):
                if item == path:
                    respond(root, n, result=c["symbols"][path])
            label = " paint" if path == FIRST else " scale"
            wait(run, lambda s: any(label in r for r in (s[0], s[11])))
            frames.append(frame(run, c))
        perform(run, "2j9l")
        frames.append(frame(run, c))
        require(len(requests(root)) == len(current), "motion initiated another request")
        return dict(name=name, frames=frames)


def execute(exe, vm):
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda c: record(exe, c, vm), more()))
        results.extend(
            pool.map(
                lambda p: crossed(exe, vm, *p),
                [(axis, path) for axis in ("split", "vsplit") for path in (FIRST, OTHER)],
            )
        )
    return results


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    first = None
    checks = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        results = execute(exe, vm)
        if first is None:
            first = results
        compare(first, results)
        checks[mode] = [r["name"] for r in results]
        print(mode, len(results), "additional outline comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(checks, indent=2) + "\n")
