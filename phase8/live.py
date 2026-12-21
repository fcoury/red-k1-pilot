"""End-to-end checks for display, navigation, cancellation and background replies."""

import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases import FILES, edit
from check import native, command, verify_builds, opened
from freeze import fixed
from harness import WORK, encode, project, tool, until, events, wait_quit
from terminal import launch, start, rows, wait, send


def require(condition, what):
    if not condition:
        raise ValueError(what)


def notice(run, value):
    return wait(
        run, lambda screen: value.lower() in screen[-1].lower() and not screen[-1].startswith(":")
    )


def finish(run, save=False):
    command(run, "wq" if save else "qa!")
    wait_quit(run)


def color_check(run, tokens):
    # Check the actual terminal's foreground sequence, independently of
    # the token adapter. tmux may split SGR styles across adjacent runs.
    color = None
    seen = set()
    for line in rows(run, True):
        for span in re.split(r"(\x1b\[[0-9;]*m)", line):
            if span.startswith("\x1b["):
                fields = [int(x or "0") for x in span[2:-1].split(";")]
                while fields:
                    code = fields.pop(0)
                    if code in (0, 39):
                        color = None
                    if code in (38, 48) and len(fields) >= 4 and fields[0] == 2:
                        if code == 38:
                            color = tuple(fields[1:4])
                        fields = fields[4:]
            else:
                for text, rgb in tokens.items():
                    if text in span and color == rgb:
                        seen.add(text)
    require(set(tokens) == seen, f"missing terminal colors {set(tokens)-seen}")


def highlight(program):
    k1 = "\nfn answer(): i32 {\n  let value = 42\n  // hello\n}\n"
    with project({"demo.k1": k1, "sample.rs": "\nfn example() {\n    let ready = true;\n}\n"}) as (
        root,
        ws,
    ):
        with launch(program, ws, ["demo.k1", "sample.rs"]) as run:
            start(run)
            color_check(
                run,
                {
                    "fn": (229, 102, 107),
                    "answer": (143, 168, 200),
                    "42": (213, 164, 88),
                    "// hello": (90, 90, 102),
                },
            )
            send(run, "ji// <Esc>k")
            wait(run, lambda s: "// fn answer" in s[1] and s[-2].endswith("1:1"))
            color_check(run, {"// fn answer": (90, 90, 102)})
            send(run, "uk")
            wait(run, lambda s: "// fn" not in s[1] and s[-2].endswith("1:1"))
            color_check(run, {"answer": (143, 168, 200)})
            command(run, "bn")
            wait(run, lambda s: "sample.rs" in s[-2])
            color_check(run, {"example": (143, 168, 200), "true": (213, 164, 88)})
            command(run, "w sample.txt")
            wait(run, lambda s: "sample.txt" in s[-2])
            color_check(run, {"example": (216, 216, 222)})
            finish(run)
    return "K1 and Rust colors, edit, undo, switch, extension change"


def search(program):
    with project(FILES) as (root, ws):
        with launch(program, ws, ["--root", str(ws), "a.txt"]) as run:
            start(run)
            for i, (path, position) in enumerate(
                [
                    ("a.txt", "1:7"),
                    ("a.txt", "2:1"),
                    ("a.txt", "3:1"),
                    ("lib/b.txt", "1:3"),
                    ("lib/b.txt", "2:1"),
                    ("z.txt", "2:1"),
                    ("a.txt", "1:7"),
                ]
            ):
                command(run, "grep target" if not i else "cn")
                screen = notice(run, f"{i%6+1}/6 {path}")
                require(screen[-2].endswith(position), f"search cursor on {path}: {screen[-2]}")
            command(run, "cp")
            notice(run, "6/6 z.txt")
            command(run, "grep Absent")
            notice(run, "No matches")
            finish(run)
    with project({"a.txt": "start\n", **{f"doc-{i:04}.txt": "target\n" for i in range(150)}}) as (
        root,
        ws,
    ):
        with launch(program, ws, ["a.txt"]) as run:
            start(run)
            send(run, ":grep target")
            wait(run, lambda s: ":grep target" in s[-1])
            run("send-keys", "-t", "pilot", "Enter", "Escape")
            notice(run, "cancel")
            command(run, "grep start")
            notice(run, "1/1 a.txt")
            finish(run)
    return "navigation, wraparound, Unicode, cancellation and replacement"


def undo(program, redo):
    with project({"test.rs": "abc   \ndef \n"}) as (root, ws):
        with launch(program, ws, ["--formatter", str(tool(root, "formatter")), "test.rs"]) as run:
            start(run)
            command(run, "format")
            notice(run, "Formatted")
            require((ws / "test.rs").read_text() == "abc   \ndef \n", "wrote without save")
            send(run, "u")
            wait(run, lambda s: "[+]" not in s[-2])
            if redo:
                run("send-keys", "-t", "pilot", "C-r")
                wait(run, lambda s: "[+]" in s[-2])
            finish(run, True)
        expected = "abc\ndef\n" if redo else "abc   \ndef \n"
        require((ws / "test.rs").read_text() == expected, "wrong format history")
    return "one-step format " + ("redo" if redo else "undo")


def await_path(path):
    end = time.monotonic() + 3
    while not path.exists():
        if time.monotonic() > end:
            raise TimeoutError("fixture did not start")
        time.sleep(0.01)


def stale(program, server, action):
    original = "wait-format   \n"
    with project({"sample.rs": original, "other.rs": "other\n"}) as (root, ws):
        (root / "options.json").write_bytes(
            encode({"sync": 2, "delayed": True, "edits": [edit(0, 0, 4, "STALE")]})
        )
        args = (
            ["--lsp", str(tool(root, "server"))]
            if server
            else ["--formatter", str(tool(root, "formatter"))]
        )
        with launch(program, ws, args + ["sample.rs", "other.rs"]) as run:
            start(run)
            if server:
                opened(root)
            command(run, "format")
            if server:
                messages = until(
                    root,
                    lambda entries: any(
                        e.get("method") == "textDocument/formatting" for e in entries
                    ),
                )
                request = next(
                    e["id"] for e in messages if e["method"] == "textDocument/formatting"
                )
            else:
                await_path(root / "formatter-started")
            if action == "edit":
                send(run, "iZ<Esc>")
                wait(run, lambda s: "Zwait-format" in s[0], seconds=2)
            elif action == "switch":
                command(run, "bn")
                wait(run, lambda s: "other.rs" in s[-2], seconds=2)
            elif action == "cancel":
                command(run, "cancel")
                notice(run, "cancel")
            (root / "release").touch()
            if server:
                until(
                    root,
                    lambda es: any(
                        e.get("method") == "$/cancelRequest" and e["id"] == request for e in es
                    ),
                )
            time.sleep(0.1)
            if action == "switch":
                require("[+]" not in rows(run)[-2], "stale format modified second document")
                command(run, "bp")
                wait(run, lambda s: "sample.rs" in s[-2])
            finish(run, True)
        expected = ("Z" if action == "edit" else "") + original
        require((ws / "sample.rs").read_text() == expected, "stale reply applied")
        require((ws / "other.rs").read_text() == "other\n", "changed other file")
    return ("lsp" if server else "formatter") + " " + action


def diagnostics(program):
    with project({"sp ace.rs": "a👋b\n"}) as (root, ws):
        (root / "options.json").write_bytes(encode({"sync": 2, "diagnose": True, "fragment": True}))
        with launch(program, ws, ["--lsp", str(tool(root, "server")), "sp ace.rs"]) as run:
            start(run)
            opened(root)
            time.sleep(0.15)
            command(run, "diagnostics")
            notice(run, "fixture diagnostic")
            send(run, "iX<Esc>")
            until(root, lambda es: any(e.get("text") == "Xa👋b\n" for e in es))
            command(run, "diagnostics")
            notice(run, "No diagnostics")
            command(run, "w")
            until(root, lambda es: any(e["method"] == "textDocument/didSave" for e in es))
            finish(run)
        messages = events(root)
        names = [row["method"] for row in messages]
        for method in [
            "initialize",
            "initialized",
            "textDocument/didOpen",
            "textDocument/didChange",
            "textDocument/didSave",
            "textDocument/didClose",
            "shutdown",
            "exit",
        ]:
            require(method in names, f"missing {method} in {names}")
        require(
            all(
                e.get("uri", (ws / "sp ace.rs").as_uri()) == (ws / "sp ace.rs").as_uri()
                for e in messages
            ),
            "URI escape",
        )
    return "diagnostics, change, URI escaping, save and teardown"


def checks(program):
    reports = [
        highlight(program),
        search(program),
        undo(program, False),
        undo(program, True),
        diagnostics(program),
    ]
    for lsp in [False, True]:
        for action in ["edit", "switch", "cancel"]:
            reports.append(stale(program, lsp, action))
    return reports


if __name__ == "__main__":
    fixed()
    data = json.loads((WORK / "verified.json").read_bytes())
    verify_builds(data)
    reports = {}
    for mode in ("debug", "release", "asan"):
        reports[mode] = checks(native(mode))
        print(mode, len(reports[mode]), "terminal checks passed", flush=True)
    verify_builds(data)
    (WORK / "live.json").write_text(json.dumps(reports, indent=2) + "\n")
