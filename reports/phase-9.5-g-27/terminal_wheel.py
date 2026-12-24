"""Require SGR tracking only while a project panel needs it and check terminal teardown."""

from pathlib import Path
import json
import os
import runpy
import signal
import sys
import tempfile
import re

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g27"
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal, END, size
from check import digest

START = b"\x1b[?1000h\x1b[?1006h"
STOP = b"\x1b[?1006l\x1b[?1000l"
CASES = [
    "no-grant",
    "no-export",
    "read-only",
    "reverse",
    "unfocused",
    "mouse",
    "open",
    "close",
    "ctrl-q",
    "signal",
    "partial-signal",
    "narrow",
    "unload",
    "reload",
]


def check(program, worker, kind):
    demo = runpy.run_path(str(ROOT / "examples/panel-wheel/preview.py"))
    with tempfile.TemporaryDirectory(prefix="", dir="/private/tmp") as tmp:
        p = Path(tmp)
        demo["prepare"](p)
        args = demo["command"](program, worker)[1:]
        if kind == "read-only":
            args = args[:-3] + ["start.rs"]
        if kind == "no-grant":
            args = args[:4] + ["--grant-project-search", demo["GRANT"], "start.rs"]
        with terminal(program, p, args, signal_exit="signal" in kind) as (c, initial):

            def see(label, frame=b""):
                if label not in frame:
                    frame += c.through(label) + c.through(END)
                return frame

            def stop():
                data = c.through(b"\x1b[?1049l")
                c.pending = data + c.pending
                return data

            assert START not in see(b"Loaded project_search", initial)
            c.finish(":ProjectSearch\r")
            assert START not in see(b"Search workspace files")
            os.write(c.master, b"sky.stroke")
            assert START not in see(b"240 matches")
            if kind in ("no-grant", "no-export"):
                c.key(b"\x1b")
                c.finish(":qa!\r")
                data = stop()
                assert START not in data and STOP not in data
            else:
                os.write(c.master, b"\x11")
                data = see(b"Project Search Results")
                os.write(c.master, b"\x1b")
                dismissed = see(b"ink.rs:16:5:")
                data += dismissed
                if b"Running..." in dismissed:
                    data += see(b"\x1b[24;1H")
                assert (
                    data.count(START) == 1 and STOP not in data
                ), "missing or duplicated mouse enable"
                if "signal" in kind:
                    if kind == "partial-signal":
                        os.write(c.master, b"\x1b[<65;33;")
                    os.kill(c.proc.pid, signal.SIGTERM)
                    data = stop()
                elif kind == "ctrl-q":
                    c.finish("\x11")
                    data = stop()
                else:
                    if kind == "unfocused":
                        c.key(b"\x1b")
                    os.write(c.master, b"\x1b[<65;33;3M")
                    moved = see(b"ink.rs:15:5:")
                    assert b"ink.rs:18:5:" in moved and STOP not in moved
                    assert re.search(rb"48;2;96;96;101m[^\x1b]*ink.rs:18:5:", moved)
                    if kind == "open":
                        os.write(c.master, b"\r")
                        see(b" 18:5 ")
                    if kind == "mouse":
                        os.write(c.master, b"\x1b[<0;33;3M\x1b[<0;33;3m" * 2)
                        see(b" 16:5 ")
                    if kind == "read-only":
                        os.write(c.master, b"\rj")
                        assert b" 18:5 " not in see(b"ink.rs:19:5:")
                    if kind == "unfocused":
                        os.write(c.master, b"j")
                        see(b" 2:1 ")
                        c.key(b"\x17")
                        c.key(b"w")
                    if kind == "reverse":
                        os.write(c.master, b"\x1b[<64;36;6M")
                        see(b"ink.rs:12:5:")
                    if kind == "narrow":
                        size(c.slave, 60, 18)
                        os.kill(c.proc.pid, signal.SIGWINCH)
                        see(b"Project Search Results")
                        os.write(c.master, b"\x1b")
                        c.through(STOP)
                        os.write(c.master, b"\x17w")
                        c.through(START)
                    if kind in ("unload", "reload"):
                        c.key(b"\x1b")
                        c.finish(":plugin-" + kind + " project_search\r")
                    else:
                        os.write(c.master, b"q")
                    data = c.through(STOP)
                    c.finish(":qa!\r")
                    data += stop()
                assert data.count(STOP) == 1 and START not in data, "unbalanced mouse tracking"
        for path, text in demo["FILES"].items():
            assert (p / path).read_text() == text
    return kind


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())["host"]
    results = {}
    for mode, data in info["builds"].items():
        program = ROOT / ".work/phase9" / mode / "red-k1"
        worker = (
            ROOT / ".work/phase9" / ("debug" if mode == "debug" else "release") / "red-k1-plugins"
        )
        assert digest(program.read_bytes()) == data["sha256"]
        assert digest(worker.read_bytes()) == info["workers"][worker.parent.name]
        results[mode] = [check(program, worker, k) for k in CASES]
        print(mode, results[mode], flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
