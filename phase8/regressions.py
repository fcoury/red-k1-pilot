"""Public regression checks from the two independent draft reviews."""

import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import MODES, command, format_result, native, run_cases, verify_builds
from freeze import fixed
from harness import (
    WORK,
    colored,
    compare,
    encode,
    events,
    project,
    reference,
    tool,
    until,
    wait_quit,
)
from live import finish, notice, require
from terminal import launch, send, start, wait

FILES = {
    "bom.txt": "\ufeffx\n👋x\n",
    ".git/config": "",
    ".gitignore": "*.log \n",
    ".ignore": "*.tmp   \n",
    ".rgignore": "*.gz \n",
    "a.log": "x",
    "sub/b.tmp": "x",
    "c.gz": "x",
}
CASES = [
    dict(id="ignore-bom", op="search", text="x"),
    dict(id="json-number", op="syntax", file="v.json", text="[1]"),
    dict(id="json-escape", op="syntax", file="v.json", text='{"v":192.8,"t":"a\\nb\\u0043"}'),
]


def expected(profile):
    rows = reference(profile, CASES[:1], FILES)
    syntax = reference(profile, CASES[1:], FILES)
    for case, (name, spans) in zip(CASES[1:], syntax, strict=True):
        rows.append([name, colored(case["text"], spans)])
    return rows


def navigation(program):
    with project({"a.txt": "x\n", "b.txt": "x\n", "c.txt": "x\n"}) as (_, ws):
        with launch(program, ws, ["a.txt"]) as run:
            start(run)
            command(run, "grep x")
            notice(run, "1/3 a.txt")
            command(run, "cn")
            notice(run, "2/3 b.txt")
            send(run, "iZ<Esc>")
            wait(run, lambda s: "Zx" in s[0])
            for cmd, target in [("cp", "1/3 a.txt"), ("cn", "3/3 c.txt"), ("cp", "1/3 a.txt")]:
                command(run, cmd)
                notice(run, target)
            finish(run)
    with project(FILES) as (_, ws):
        with launch(program, ws, ["bom.txt"]) as run:
            start(run)
            command(run, "grep x")
            notice(run, "1/2 bom.txt")
            send(run, "iZ<Esc>")
            wait(run, lambda s: "Zx" in s[0])
            command(run, "cn")
            notice(run, "Search result changed")
            finish(run, True)
        require((ws / "bom.txt").read_bytes() == "\ufeffZx\n👋x\n".encode(), "BOM jump")


def options(**extra):
    return dict(change=2, openClose=True, **extra)


# Each tuple gives the handshake capability, action after the first save
# and expected payload for each didSave. None means no save notification.
SAVES = {
    "edit": (2, "edit", False),
    "switch": (1, "switch", False),
    "twice": (2, "repeat", False),
    "no-save": (options(save=False), "edit", None),
    "omitted": (options(), "edit", None),
    "boolean": (options(save=True), "edit", False),
    "empty": (options(save={}), "edit", False),
    "text": (options(save={"includeText": True}), "edit", True),
    "ready": (options(save={"includeText": True}), "ready", True),
    "full": (dict(change=1, openClose=True, save={"includeText": True}), "modified", True),
    "disabled": (0, "repeat", None),
}


def saved(program, name):
    sync, action, include = SAVES[name]
    with project({"a.rs": "a\n", "b.rs": "b\n"}) as (root, ws):
        (root / "options.json").write_bytes(encode(dict(sync=sync)))
        args = ["--lsp", str(tool(root, "save_server")), "a.rs", "b.rs"]
        with launch(program, ws, args) as run:
            start(run)
            until(root, lambda log: any(e["method"] == "initialize" for e in log))
            if action == "ready":
                (root / "release").touch()
                until(root, lambda log: any(e["method"].endswith("/didOpen") for e in log))
            if action == "modified":
                send(run, "iY<Esc>")
                wait(run, lambda screen: "Ya" in screen[0])
            command(run, "w")
            notice(run, "Written")
            if action == "repeat":
                command(run, "w")
                notice(run, "Written")
            elif action == "switch":
                command(run, "bn")
                wait(run, lambda screen: "b.rs" in screen[-2])
            else:
                send(run, "iZ<Esc>")
                wait(run, lambda screen: "Z" in screen[0])
            (root / "release").touch()
            until(root, lambda log: any(e["method"].endswith("/didOpen") for e in log))
            finish(run)

        expected = [("didOpen", "a.rs")]
        saved_text = "a\n"
        if action == "modified":
            expected.append(("didChange", "a.rs"))
            saved_text = "Ya\n"
        if include is not None:
            expected.extend([("didSave", "a.rs")] * (2 if action == "repeat" else 1))
        if action == "switch":
            expected += [("didClose", "a.rs"), ("didOpen", "b.rs")]
        elif action != "repeat":
            expected.append(("didChange", "a.rs"))
        expected.append(("didClose", "b.rs" if action == "switch" else "a.rs"))
        messages = events(root)
        require(messages[-1]["method"] == "exit", name + " teardown")
        docs = [e for e in messages if e["method"].startswith("textDocument/")]
        methods = [(e["method"].split("/")[1], e["params"]["textDocument"]["uri"]) for e in docs]
        require(methods == [(m, (ws / f).as_uri()) for m, f in expected], f"{name}: {methods}")
        changes = []
        for msg, (method, filename) in zip(docs, expected, strict=True):
            params = msg["params"]
            if method == "didOpen":
                require(params["textDocument"]["text"] == filename[0] + "\n", name + " open")
            elif method == "didSave":
                wanted = {"textDocument": {"uri": (ws / filename).as_uri()}}
                if include:
                    wanted["text"] = saved_text
                require(params == wanted, f"{name}: {params}")
            elif method == "didChange":
                changes.append(params["contentChanges"][0]["text"])
        if action == "modified":
            require(changes == ["Ya\n", "ZYa\n"], name + " full changes")
        elif action in ("edit", "ready"):
            require(changes == ["Z"], name + " incremental")
        require((ws / "a.rs").read_bytes() == saved_text.encode(), name + " disk")


def quick_save(program):
    with project({"a.rs": "a\n"}) as (root, ws):
        (root / "options.json").write_bytes(encode(dict(sync=options(save={"includeText": True}))))
        with launch(program, ws, ["--lsp", str(tool(root, "save_server")), "a.rs"]) as run:
            start(run)
            until(root, lambda log: any(e["method"] == "initialize" for e in log))
            send(run, "iZ<Esc>")
            wait(run, lambda screen: "Za" in screen[0])
            command(run, "wq")
            deadline = time.monotonic() + 2
            while (ws / "a.rs").read_bytes() != b"Za\n":
                if time.monotonic() >= deadline:
                    raise TimeoutError("write stalled during handshake")
                time.sleep(0.01)
            # Past the short exit allowance, within the four-second startup deadline.
            time.sleep(0.6)
            (root / "release").touch()
            wait_quit(run)
        log = events(root)
        expected = {"textDocument": {"uri": (ws / "a.rs").as_uri()}, "text": "Za\n"}
        saves = [e["params"] for e in log if e["method"] == "textDocument/didSave"]
        require(saves == [expected] and log[-1]["method"] == "exit", "save during shutdown")


if __name__ == "__main__":
    fixed()
    scored = "--scored" in sys.argv[1:]
    info = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify_builds(info)
    original = expected("debug")
    compare(original, expected("release"))
    reports = {}
    for mode in MODES:
        compare(original, run_cases(mode, CASES, FILES))
        program = native(mode)
        navigation(program)
        quick_save(program)
        for name in SAVES:
            saved(program, name)
        checks = [c["id"] for c in CASES] + ["stale-navigation", "bom-jump", "quick-save", *SAVES]
        for text in ["bad-output", "wait-format"]:
            result = format_result(program, dict(op="format", text=text + "   \n"))
            require(result == {"error": "formatter failed"}, text)
            checks.append(text)
        reports[mode] = checks
        print(mode, len(checks), "public regression checks passed", flush=True)
    verify_builds(info)
    (WORK / "regressions.json").write_text(json.dumps(reports, indent=2) + "\n")
