"""Storage and ownership probes in temporary workspaces."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_recall import WORK, host, fixed, verify, require
from reference_recall import (
    red,
    status,
    PROFILES,
    prompt,
    record,
    case,
    opened,
    command,
    capture,
    press,
    wait,
    rows,
    frame,
    visible,
    picker_history,
    history,
    OLD,
    NEW,
    WORD,
    PICKER_KEY,
)
from reference_find import launch, start, end, PLUGIN, GRANT
from live_recall import raw, expect, cancelled

MALFORMED = {
    "null-root": None,
    "not-list": "one",
    "numeric": [1],
    "nested": [{"bad": "value"}],
    "nul": ["a\0b"],
    "escape": ["\x1b[2J"],
    "cr": ["a\rb"],
    "lf": ["a\nb"],
    "c1": ["a\x85b"],
    "size": ["x" * 4097],
    "separator": ["a\u2028b"],
    "old-outside": [False] + [WORD] * 100,
}
SPECIAL = [
    "null-map",
    "bad-map",
    "oversize-write",
    "other-root",
    "other-owner",
    "legacy-null",
    "legacy-missing",
    "older100",
    "whitespace",
    "withdraw",
    "wrong-direction",
    "resize",
    "grapheme",
    "restart",
    "get",
    "set",
]
DISPLAY = {
    "tab": ("foo\tbar", "foobar"),
    "tabs": ("foo\t\tbar", "foobar"),
    "combining": ("\u0301abc", "abc"),
    "joiner": ("\u200dabc", "abc"),
    "space-zero": ("\u200babc", "abc"),
    "edge62": ("a" + "b" * 61, "a" + "b" * 61),
    "tail63": ("Za" + "b" * 61, "a" + "b" * 61),
    "wide": ("月" + "b" * 60, "月" + "b" * 60),
}
FORWARD = ["unvisited", "restored", "detached"]
COMMON = list(DISPLAY) + FORWARD
ALL = [*MALFORMED, *SPECIAL, "bad-blank", "bad-blank-type", "bad-blank-recall", *COMMON]


def shared(exe, vm, name):
    if name in FORWARD:
        steps = [WORD]
        if name != "unvisited":
            steps += [OLD, NEW]
        if name == "detached":
            steps += ["z", "BSpace"]
        c = case(
            name,
            *steps,
            "Down",
            NEW,
            entries=["opens"],
            body="orchid39 one\norchid39 two\n",
            accept="Enter",
        )
        result = record(exe, c, vm)
        expected = "1:1" if name == "restored" else "2:1"
        require(result["final"]["position"] == expected, "wrong Enter row")
        return
    query, shown = DISPLAY[name]
    c = case(name, entries=[query], body=query + "\n")
    with opened(exe, c, vm) as (root, run):
        command(run, "ProjectSearch")
        capture(run, "")
        press(run, OLD)
        s = wait(run, lambda s: status(s) == "1 matches")
        require(prompt(s, vm) == shown, repr(prompt(s, vm)))
        if len(query) < 20:
            require(any("blue.txt" in row and shown in row for row in s), "truncated detail")
        press(run, "Enter")
        wait(run, lambda s: not visible(s) and "blue.txt" in s[-2])
        require(
            picker_history(root, vm) == [query] and history(root, vm)[0] == query,
            "modified raw query",
        )


def restart(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        for d in ("one", "two"):
            (root / d).mkdir()
            (root / d / "file.txt").write_text("a moth\nb leaf\n")
        for d, q in [("one", "moth"), ("two", "leaf"), ("one", "moth"), ("two", "leaf")]:
            args = [
                "--plugin-host",
                str(vm),
                "--plugin",
                "project_search.lua",
                "--plugin-state",
                ".state",
                "--root",
                d,
                "--grant-project-search",
                GRANT,
                "--grant-project-open",
                GRANT,
                d + "/file.txt",
            ]
            with launch(exe, root, args) as run:
                start(run)
                wait(run, lambda s: "Loaded project_search" in s[-1])
                command(run, "ProjectSearch")
                capture(run, "")
                press(run, OLD)
                path = root / ".state"
                saved = (
                    json.loads(path.read_bytes())["owners"]["project_search"][PICKER_KEY]
                    if path.exists()
                    else {}
                )
                if str(root.resolve() / d) in saved:
                    expect(run, q)
                    press(run, "Escape")
                    wait(run, lambda s: not visible(s))
                else:
                    time.sleep(0.17)
                    expect(run, "")
                    press(run, q)
                    capture(run, q)
                    press(run, "Enter")
                    wait(run, lambda s: not visible(s) and q in s[0 if d == "one" else 1])
                end(run)
        keys = json.loads(path.read_bytes())["owners"]["project_search"][PICKER_KEY]
        require(
            keys == {str(root.resolve() / "one"): ["moth"], str(root.resolve() / "two"): ["leaf"]},
            "cross-root history",
        )
        require(path.stat().st_mode & 0o077 == 0, "public history")


def exercise(exe, vm, name):
    if name in COMMON:
        return shared(exe, vm, name)
    if name.startswith("bad-blank"):
        c = case(
            name,
            entries=["  "],
            plugin=[1] if name == "bad-blank-type" else ["bad\x1b"],
            body="a  b\n",
        )
        c["files"]["src/ink.txt"] = "start\n"
        with opened(exe, c, vm) as (root, run):
            before = (root / ".state").read_bytes()
            command(run, "ProjectSearch")
            capture(run, "")
            press(run, OLD if name == "bad-blank-recall" else "  ")
            wait(run, lambda s: status(s) == "1 matches")
            press(run, "Enter")
            cancelled(root, run, before)
            require("unavailable" in rows(run)[-1].lower(), "missing invalid state notice")
        return
    if name == "restart":
        restart(exe, vm)
        return
    c = case(name, entries=["start", WORD])
    if name == "whitespace":
        c["files"]["src/ink.txt"] = "start\n"
        c["files"]["lib/blue.txt"] = "  \n"
    if name == "older100":
        c["entries"] = ["excluded"] + ["term" + str(i) for i in range(100)]
    if name == "grapheme":
        c["entries"] = ["x👩‍💻"]

    def modify(root, script, args):
        state = root / ".state"
        data = json.loads(state.read_bytes())
        owners = data["owners"]
        owner = owners["project_search"]
        entries = owner[PICKER_KEY]
        key = str(root.resolve())
        if name in MALFORMED:
            entries[key] = MALFORMED[name]
        if name == "null-map":
            owner[PICKER_KEY] = None
        if name == "bad-map":
            owner[PICKER_KEY] = ["other"]
        if name == "other-owner":
            owners["other"] = {PICKER_KEY: [False]}
        if name == "other-root":
            entries["/else"] = [False]
        if name == "legacy-null":
            owner["history_by_cwd"] = None
        if name == "legacy-missing":
            del owner[PICKER_KEY]
        if name == "oversize-write":
            owners["elsewhere"] = {"pad": ""}
            pad = 524285 - len(json.dumps(data, separators=(",", ":")).encode())
            owners["elsewhere"]["pad"] = "x" * pad
        if name in ("get", "set"):
            access = (
                "ctx.storage."
                + name
                + '("'
                + PICKER_KEY
                + '"'
                + (', "oops"' if name == "set" else "")
                + ")"
            )
            with script.open("a") as f:
                f.write(
                    '\nred.command{name="Attack",run=function(ctx) local _,e='
                    + access
                    + ';ctx.ui.message(e and "denied" or "exposed") end}\n'
                )
        state.write_text(json.dumps(data, separators=(",", ":")))

    with opened(exe, c, vm, modify=modify) as (root, run):
        state = root / ".state"
        before = state.read_bytes()
        if name in ("get", "set"):
            command(run, "Attack")
            wait(
                run,
                lambda s: any(
                    msg in s[-1].lower() for msg in ("denied", "failed", "invalid", "exposed")
                ),
            )
            require("exposed" not in rows(run)[-1].lower(), "worker accessed host history")
            cancelled(root, run, before)
            return
        command(run, "ProjectSearch")
        if name in MALFORMED or name in ("null-map", "bad-map"):
            wait(
                run,
                lambda s: any(msg in s[-1].lower() for msg in ("unavailable", "invalid", "failed")),
            )
            cancelled(root, run, before)
            return
        capture(run, "")
        if name == "legacy-missing":
            press(run, OLD)
            time.sleep(0.18)
            expect(run, "")
            press(run, "Escape")
            cancelled(root, run, before)
            return
        if name == "whitespace":
            press(run, "  ")
            wait(run, lambda s: "matches" in str(s) and "blue.txt" in str(s))
            press(run, "Enter")
            require(frame(run, c, 0)["file"] == "blue.txt", "blank result")
            require(state.read_bytes() == before, "recorded blank")
            return
        if name == "older100":
            raw(run, b"\x08" * 102)
            expect(run, "term0")
        elif name == "grapheme":
            press(run, OLD)
            capture(run, "x👩‍💻")
            raw(run, b"\x7f")
            expect(run, "x")
        elif name == "resize":
            press(run, "unmatched")
            expect(run, "unmatched")
            press(run, OLD)
            expect(run, WORD)
            run("resize-window", "-t", "pilot", "-x", "101", "-y", "30")
            wait(run, lambda s: len(s) == 30 and visible(s))
            press(run, NEW)
            expect(run, "unmatched")
        elif name == "withdraw":
            raw(run, b"\x08\x0c\r")
            expect(run, "")
        elif name == "wrong-direction":
            raw(run, b"\x1b[104;2u\x1b[108;4u")
            time.sleep(0.2)
            expect(run, "")
        else:
            press(run, OLD)
            expect(run, WORD)
            press(run, OLD)
            expect(run, "start")
            press(run, "Enter")
            if name == "oversize-write":
                cancelled(root, run, before)
                require("512 KiB" in rows(run)[-1], "missing capacity error")
            else:
                require(frame(run, c, 0)["file"] == "blue.txt", "missing target")
                require(
                    picker_history(root, vm) == ["start", WORD, "start"]
                    and history(root, vm)[0] == "start",
                    "wrong histories",
                )
            return
        press(run, "Escape")
        cancelled(root, run, before)


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for p in PROFILES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results["rust-" + p] = list(pool.map(lambda n: check(red(p), None, n), COMMON))
        print(p, len(COMMON), "Rust controls passed", flush=True)
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "review checks passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
