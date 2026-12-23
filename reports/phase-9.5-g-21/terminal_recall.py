"""Verify the actual programs with terminal restoration and interrupted searches."""

from pathlib import Path
import json
import os
import runpy
import signal
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g21"
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal, END
from check import digest


def check(program, worker, kind):
    demo = runpy.run_path(str(ROOT / "examples/query-history/preview.py"))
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
                if kind == "draft":
                    os.write(c.master, b"zebra")
                    see(b"0 matches")
                os.write(c.master, b"\x08")
                see(b"4 matches")
                if kind == "draft":
                    os.write(c.master, b"\x0c")
                    see(b"zebra")
                    see(b"0 matches")
                    os.write(c.master, b"\x08")
                    see(b"4 matches")
                if kind == "replace":
                    os.write(c.master, b"[(]3")
                    see(b"1 matches")
                os.write(
                    c.master,
                    b"\x13" if kind == "horizontal" else b"\x16" if kind == "vertical" else b"\r",
                )
                see(
                    b"12:9 "
                    if kind == "replace"
                    else b"8:12 [2/2]" if kind in ("horizontal", "vertical") else b" 8:12 "
                )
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
            for k in ("horizontal", "vertical", "replace", "draft", "signal-idle", "signal-busy")
        ]
        print(mode, results[mode], flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
