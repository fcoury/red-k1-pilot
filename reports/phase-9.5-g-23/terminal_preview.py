"""Verify the actual programs with terminal restoration and interrupted searches."""

from pathlib import Path
import json
import os
import runpy
import signal
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g23"
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal, END
from check import digest


def check(program, worker, kind):
    demo = runpy.run_path(str(ROOT / "examples/search-preview/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        p = Path(tmp)
        demo["prepare"](p)
        args = demo["command"](program, worker)[1:]
        with terminal(program, p, args, signal_exit=kind.startswith("signal")) as (c, initial):

            def see(label, frame=b""):
                if label not in frame:
                    c.through(label)
                    c.through(END)

            see(b"Loaded project_search", initial)
            c.finish(":ProjectSearch\r")
            see(b"Search workspace files")
            if kind == "signal-idle":
                os.kill(c.proc.pid, signal.SIGTERM)
            elif kind == "signal-busy":
                (p / "dense.txt").write_text("unrelated\n" * 40000)
                os.write(c.master, b"stroke")
                see(b"Searching (0/500)")
                os.kill(c.proc.pid, signal.SIGTERM)
            else:
                os.write(c.master, b"sky.stroke")
                see(b"18 matches")
                os.write(c.master, b"\x1b[14~" if kind == "f4" else b"\x1bp")
                see(b"src/:24:5")
                if kind == "restore":
                    os.write(c.master, b"\x1bOS")
                    restored = c.through(b"18 matches") + c.through(END)
                    assert b"src/:24:5" not in restored and restored.count(b"// Dawn") >= 2
                os.write(c.master, {"horizontal": b"\x13", "vertical": b"\x16"}.get(kind, b"\r"))
                see(b"12:5 [2/2]" if kind in ("horizontal", "vertical") else b" 12:5 ")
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
            for k in ("horizontal", "vertical", "f4", "restore", "signal-idle", "signal-busy")
        ]
        print(mode, results[mode], flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
