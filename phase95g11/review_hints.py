"""Reproduce the original invalid offset and all independently reported differences."""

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
    request,
    respond,
    opened,
    keys,
    wait,
    rows,
    frame,
    send,
)
from revision import malformed
from cases_hints import case, hint
from verify_hints import verify, fixed, host, require

TESTS = [
    "v1-invalid",
    "zero-width",
    "empty-table",
    "comments",
    "at-limit",
    "expanded",
    "eof",
    "horizontal",
    "search",
    "return",
]


def seen(run, label):
    return wait(run, lambda s: any(label in r for r in s[:-2]))


def check(exe, vm, name):
    c = case(name, [], doc="x\n")
    if name == "v1-invalid":
        c = malformed()
    if name in ("empty-table", "comments"):
        c["settings"] = "[plugin_config.inlay_hints]\n" + (
            "# defaults\n" if name == "comments" else ""
        )
    if name == "eof":
        c["files"]["sample.rs"] = "x"
    if name == "horizontal":
        c["files"]["sample.rs"] = "x" * 100 + "\ny\n" + "z" * 30 + "\n"
    if name in ("search", "return"):
        c["files"]["sample.rs"] = "a\n" * 21 + "x\nfindme\n"
    with opened(exe, c, vm) as (root, run):
        request(root, run)
        if name == "v1-invalid":
            respond(root, result=c["result"])
            if vm:
                request(root, run, 1)
                require("=>" not in rows(run)[0], "split surrogate accepted")
                respond(root, 1, result=[hint("valid", 0, 5)])
                seen(run, "=> valid")
                return "rejected then recovered"
            seen(run, "=> é,🌐")
            return "rendered split surrogate"
        if name == "zero-width":
            respond(root, result=[hint("a\u200bb", 0, 1)])
            seen(run, "=> a b")
            line = frame(run, 1)["lines"][0]
            require(
                len(line["ink"]) == 3
                and line["ink"][0][1]
                and not line["ink"][1][1]
                and line["ink"][2][1],
                "wrong blank style",
            )
        if name in ("empty-table", "comments"):
            request(root, run, 1)
            respond(root, 1, result=[hint("T", 0, 0), hint("arg:", 0, 0, 2)])
            seen(run, "x => T")
            respond(root, result=[hint("old", 0, 0)])
            time.sleep(0.2)
            require("x => T" in rows(run)[0], "older activation took effect")
        if name in ("at-limit", "expanded"):
            n = 65532 if name == "at-limit" else 65533
            respond(root, result=[hint("X" * n, 0, 1)])
            seen(run, "x => XXXXXX")
            send(run, "iY<Esc>")
            request(root, run, 1)
            respond(root, 1, result=[hint("T", 0, 1)])
            seen(run, "Yx => T")
        if name == "eof":
            respond(root, result=[])
            wait(run, lambda s: (root / "sent-0").exists())
            keys(run, ["A", "Enter"])
            req = request(root, run, 1)
            require(
                req["params"]["range"]["end"] == dict(line=2, character=0), "missing insert row"
            )
            respond(root, 1, result=[hint("T", 1, 0)])
            seen(run, "2  => T")
            keys(run, ["Escape"])
            wait(run, lambda s: "NORMAL" in s[-2] and "=>" not in s[1])
        if name == "horizontal":
            marks = [hint("A", 1, 0), hint("B", 2, 0)]
            respond(root, result=marks)
            seen(run, "y => A")
            send(run, "$")
            wait(run, lambda s: "1:100" in s[-2])
            if vm:
                request(root, run, 1)
                respond(root, 1, result=marks)
            seen(run, "2  => A")
            require("3 zzzzzz => B" in rows(run)[2], "wrong horizontal anchor")
        if name in ("search", "return"):
            respond(root, result=[hint("present", 21, 0)])
            seen(run, "x => present")
            keys(run, ["/findme"])
            wait(run, lambda s: "findme" in s[-1])
            if name == "search":
                keys(run, ["Enter"])
                wait(run, lambda s: "23:1" in s[-2])
                if vm:
                    req = request(root, run, 1)
                    require(req["params"]["range"]["end"]["line"] == 23, "wrong scrolled range")
                    respond(root, 1, result=[hint("present", 21, 0)])
                seen(run, "x => present")
            else:
                if vm:
                    request(root, run, 1)
                keys(run, ["Escape"])
                wait(run, lambda s: "NORMAL" in s[-2])
                if vm:
                    request(root, run, 2)
                    respond(root, 1, result=[hint("stale", 21, 0)])
                    time.sleep(0.15)
                    require("=>" not in str(rows(run)[:-2]), "returned to a stale view")
                    respond(root, 2, result=[hint("fresh", 21, 0)])
                    seen(run, "x => fresh")
                else:
                    seen(run, "x => present")
        return "passed"


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            checks = list(pool.map(lambda n: check(exe, vm, n), TESTS))
        results[mode] = dict(zip(TESTS, checks, strict=True))
        print(mode, len(checks), "review outcomes checked", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
