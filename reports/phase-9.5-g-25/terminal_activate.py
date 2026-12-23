"""Verify the actual programs with terminal restoration and interrupted searches."""

from pathlib import Path
import json
import os
import runpy
import signal
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g25"
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal, END
from check import digest


def check(program, worker, kind):
    demo = runpy.run_path(str(ROOT / "examples/panel-open/preview.py"))
    with tempfile.TemporaryDirectory(prefix="", dir="/private/tmp") as tmp:
        p = Path(tmp)
        demo["prepare"](p)
        args = demo["command"](program, worker)[1:]
        if kind == "unguarded":
            args = args[:4] + ["--grant-project-search", demo["GRANT"], "ink.rs"]
        with terminal(program, p, args, signal_exit=kind.startswith("signal")) as (c, initial):

            def see(label, frame=b""):
                if label not in frame:
                    c.through(label)
                    c.through(END)

            see(b"Loaded project_search", initial)
            if kind == "guard":
                c.type("iDraft\x1b")
            c.finish(":ProjectSearch\r")
            see(b"Search workspace files")
            if kind == "unguarded":
                c.finish("\x11")
            elif kind == "signal-idle":
                os.kill(c.proc.pid, signal.SIGTERM)
            elif kind == "signal-busy":
                (p / "dense.txt").write_text("unrelated\n" * 40000)
                os.write(c.master, b"stroke")
                see(b"Searching (0/500)")
                os.kill(c.proc.pid, signal.SIGTERM)
            else:
                os.write(c.master, b"sky.stroke")
                see(b"28 matches")
                os.write(c.master, b"\x11\x1b" if kind == "burst" else b"\x11")
                see(b"Project Search Results")
                if kind == "signal-panel":
                    os.kill(c.proc.pid, signal.SIGTERM)
                else:
                    if kind != "burst":
                        os.write(c.master, b"\x1b")
                    see(b"ink.rs:16:5:")
                    if kind == "guard":
                        c.key(b"j")
                        os.write(c.master, b"\x11")
                        see(b"Unwritten changes")
                    if kind in ("open", "repeat", "burst", "signal-open"):
                        c.key(b"j")
                        os.write(c.master, b"\r")
                        see(b" 13:5 ")
                        if kind == "repeat":
                            c.key(b"G")
                            os.write(c.master, b"\r")
                            see(b" 39:5 ")
                    if kind == "signal-open":
                        os.kill(c.proc.pid, signal.SIGTERM)
                    elif kind == "export":
                        c.finish("\x11")
                    else:
                        c.key(b"q")
                        c.finish(":qa!\r")
        for name, body in demo["FILES"].items():
            assert (p / name).read_text() == body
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
        results[mode] = [
            check(program, worker, k)
            for k in (
                "open",
                "repeat",
                "signal-open",
                "export",
                "burst",
                "close",
                "guard",
                "unguarded",
                "signal-idle",
                "signal-busy",
                "signal-panel",
            )
        ]
        print(mode, results[mode], flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
