"""Compare additional containment, icon, fallback and editing journeys."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_chain import WORK, host, verify, require, fixed, record, compare
from reference_chain import (
    PROFILES,
    red,
    opened,
    request,
    respond,
    pair,
    stable,
    send,
    wait,
    command,
    rows,
)
from cases_chain import case, sym, tree, region, DOC


def more():
    for kind in (1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 17, 22, 23, 24, 26):
        yield case(f"kind-{kind}", symbols=[sym("Member", kind=kind)], light=kind % 2 == 0)
    yield case("empty-only", ["l"], [sym("z", (0, 0), (0, 1))])
    yield case("right-edge", ["3l", "l", "h"], [sym("short", (0, 3), (0, 4))])
    yield case("disjoint", ["3l", "2l", "l"], [sym("a", (0, 0), (0, 3)), sym("b", (0, 4), (0, 6))])
    yield case(
        "flat",
        ["3l"],
        [dict(name="flat", kind=5, location=dict(uri="$uri", range=region((0, 0), (2, 0))))],
    )
    yield case(
        "missing-parent",
        ["4l", "j"],
        [sym("outside", (1, 0), (4, 0), children=[sym("child", (0, 0), (0, 7))])],
    )
    yield case(
        "partial-parent", ["3l", "2l"], [sym("small", (0, 1), (0, 4), children=[sym("broad")])]
    )
    yield case(
        "deeper-wins", ["4l"], [sym("wide", children=[sym("nested")]), sym("tiny", (0, 2), (0, 5))]
    )
    yield case(
        "mixed-ends", ["j", "2j"], [sym("earliest", (0, 0), (1, 0)), sym("later", (0, 0), (2, 0))]
    )
    yield case("combining", ["3l", "l", "l"], [sym("word", (0, 3), (0, 6))], body="// éabc\n")
    yield case("surrogate", ["3l", "l", "2l"], [sym("star", (0, 3), (0, 6))], body="// 😀abc\n")
    yield case("duplicate", ["2j8l"], [sym("same", children=[sym("same", (2, 8), (4, 9))])])
    yield case("id-colons", ["j"], [sym("outer:module", children=[sym("inner::function")])])
    yield case("icon-off", ["2j8l"], options='[plugin_config.barbecue.icons.overrides]\nmethod=""')
    yield case("label-overflow", ["2j8l"], [sym("name" * 25, children=[sym("inner")])], width=48)
    yield case("many", ["2l"], [sym(f"same{i}") for i in range(130)])
    yield case("late", ["2j8l"], [sym(f"none{i}", (7, 0), (7, 1)) for i in range(256)] + tree())


def refresh(exe, vm, kind):
    c = case(kind)
    with opened(exe, c, vm) as (root, run):
        pair(root, run, c)
        for i in range(2):
            respond(root, i, result=tree())
        wait(run, lambda s: " paint" in s[0])
        send(run, "2j8l")
        wait(run, lambda s: "draw" in s[0])
        send(run, "iZ<Esc>")
        request(root, run, 2)
        frames = [stable(run, c)]
        send(run, "3j")
        frames.append(stable(run, c))
        if kind == "empty":
            respond(root, 2, result=[])
        elif kind == "outside":
            respond(root, 2, result=[sym("new", (0, 0), (0, 3))])
        else:
            respond(root, 2, result=[sym("updated")])
        wait(run, lambda s: (root / "sent-2").exists())
        frames.append(stable(run, c))
        return dict(name=kind, frames=frames)


def execute(exe, vm):
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda c: record(exe, c, vm), more()))
        results.extend(pool.map(lambda k: refresh(exe, vm, k), ("empty", "outside", "updated")))
    return results


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    checks = {}
    expected = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        results = execute(exe, vm)
        if expected is None:
            expected = results
        compare(expected, results)
        checks[mode] = [r["name"] for r in results]
        print(mode, len(results), "additional symbol comparisons passed", flush=True)
    verify(receipt)
    (WORK / "regressions.json").write_text(json.dumps(checks, indent=2) + "\n")
