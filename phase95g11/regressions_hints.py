"""Compare rendering, stable ordering and view changes with both real Red profiles."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_hints import (
    WORK,
    PROFILES,
    red,
    command,
    opened,
    request,
    respond,
    compare,
    keys,
    wait,
    rows,
    send,
    frame,
)
from cases_hints import case, hint, PARAMETERS, LIGHT, DOC, sample
from verify_hints import fixed, verify, host, require, record

TALL = "".join(f"let a{x} = 1;\n" for x in range(70))


def more():
    yield case("type-without-colon", [hint("usize")])
    yield case("no-kind", [hint(": i32", kind=None)])
    yield case("part-order", [hint([{"value": ": Vec<"}, {"value": "String"}, {"value": ">"}])])
    yield case(
        "parameter-parts", [hint([dict(value="count"), dict(value=":")], kind=2)], PARAMETERS
    )
    yield case("empty-parts", [hint([]), hint([dict(value="")]), hint(": visible", 2)])
    yield case("hide-parameters", [hint("input:", kind=2)], PARAMETERS.replace("true", "false"))
    yield case(
        "annotation-only", [hint("hello:", kind=2), hint("world:", col=2, kind=2)], PARAMETERS
    )
    yield case("unknown-kind", [hint("other", kind=72), hint("real")])
    yield case("parameter-empty", [hint(":", kind=2), hint(": int")], PARAMETERS)
    yield case("combining", [hint(": A", 0, 5), hint(": B", 0, 4)], doc="// é 🪶\n")
    yield case("cjk", [hint(": 表", 0, 2), hint("🟣", 0, 0)], doc="世界\n")
    yield case("inline-style", [hint("☀️", 1, 2), hint("Apple", 0, 1)], LIGHT)
    yield case("blank-row", [hint("hint", 1, 0)], doc="let a=1;\n\n")
    yield case(
        "metadata", [hint("note", paddingLeft=True, paddingRight=True, tooltip="ignored", data=42)]
    )
    yield case(
        "ignore-command",
        [hint([dict(value="typed", command={"command": "ignore", "title": "Ignore"})])],
    )
    yield case("last-column", [hint("end", 0, 6)], doc="💚abcd")
    yield case("crlf", [hint("ok", 0, 4)], doc="abcd\r\nefgh\r\n")
    yield case("sparse", [hint("first", 0, 0), hint("last", 21, 0)], doc=TALL)
    yield case("reversed", [hint(str(i), col=16 - i) for i in range(10)])
    yield case("equal", [hint(str(i), col=3) for i in range(10)])
    yield case("leading-parameter", [hint("arg:", col=0, kind=2), hint(": T", col=17)], PARAMETERS)
    yield case("colon", [hint("::Result"), hint("a::", kind=2)], PARAMETERS)
    yield case("none", [hint("  :  "), hint("   ", kind=2)], PARAMETERS)
    yield case("mixed-end", [hint(": A", 0, 3), hint(": B", 1, 1), hint("n:", 1, 2, 2)], PARAMETERS)


def changes(exe, vm, kind):
    c = case(kind, [], doc=TALL if kind == "scroll" else DOC)
    if kind == "switch":
        c["files"]["other.rs"] = "fn other() {}\n"
    if kind == "wrap":
        c = case(kind, [], doc="a" * 88 + "\nnext\n", wrap=True)
    with opened(exe, c, vm) as (root, run):
        before = request(root, run)
        if kind == "wrap":
            respond(root, result=[hint("wrapped", 0, 3), hint("next", 1, 1)])
            wait(run, lambda s: "=> wrapped" in s[1] and "=> next" in s[2])
            return dict(
                name=kind,
                rows=[line.split(" => ")[-1] for line in rows(run)[1:3]],
                range=before["params"]["range"],
            )
        respond(root, result=[hint("original", 0, 1)])
        wait(run, lambda s: "=> original" in s[0])
        if kind == "switch":
            command(run, "bn")
        elif kind == "edit":
            send(run, "iZ<Esc>")
        elif kind == "scroll":
            send(run, "31j")
        elif kind == "cursor":
            send(run, "j")
            wait(run, lambda s: s[-2].endswith(" 2:1"))
            time.sleep(0.28)
            require(not (root / "request-1").exists(), "unnecessary refresh")
            return dict(name=kind, frame=frame(run, 5))
        elif kind == "retry":
            send(run, "iZ<Esc>")
        file = "other.rs" if kind == "switch" else "sample.rs"
        second = request(root, run, 1, file)
        index = 1
        if kind == "retry":
            respond(root, 1, error=dict(code=-32801, message="Content modified"))
            second = request(root, run, 2)
            index = 2
        region = second["params"]["range"]
        line = region["start"]["line"]
        respond(root, index, result=[hint("after", line, 1)])
        wait(run, lambda s: "=> after" in s[0])
        return dict(name=kind, range=region, frame=frame(run, 1))


def execute(exe, vm):
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda c: record(exe, c, vm), more()))
        results.extend(
            pool.map(
                lambda k: changes(exe, vm, k),
                ["edit", "cursor", "switch", "scroll", "wrap", "retry"],
            )
        )
    return results


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    results = {}
    expected = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        frames = execute(exe, vm)
        if expected is None:
            expected = frames
        compare(expected, frames)
        results[mode] = [c["name"] for c in frames]
        print(mode, len(frames), "additional comparisons passed", flush=True)
    verify(receipt)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
