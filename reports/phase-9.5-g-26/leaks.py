"""Check repeated panel double-clicks and editor teardown on macOS after scoring."""

import json
import os
from pathlib import Path
import pty
import select
import runpy
import signal
import subprocess
import sys
import tempfile
import termios
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import Client, END, size
from terminal import environment, configure
from check import digest

WORK = ROOT / ".work/phase95g26"


def check():
    with tempfile.TemporaryDirectory(prefix="", dir="/private/tmp") as d:
        p = Path(d)
        demo = runpy.run_path(str(ROOT / "examples/panel-mouse/preview.py"))
        demo["prepare"](p)
        configure(p, "wrap=false")
        master, slave = pty.openpty()
        size(slave, 80, 24)
        before = termios.tcgetattr(slave)
        program = ROOT / ".work/phase9/release/red-k1"
        worker = program.with_name("red-k1-plugins")
        data = json.loads((WORK / "verified.json").read_bytes())["host"]
        assert digest(program.read_bytes()) == data["builds"]["release"]["sha256"]
        assert digest(worker.read_bytes()) == data["workers"]["release"]
        proc = subprocess.Popen(
            [
                "/usr/bin/leaks",
                "-q",
                "--noContent",
                "--atExit",
                "--",
                *demo["command"](program, worker),
            ],
            cwd=d,
            env=environment(p),
            stdin=slave,
            stdout=slave,
            stderr=slave,
            start_new_session=True,
        )
        try:
            c = Client(master, slave, proc)
            c.through(END)

            def submit(keys, expected):
                if keys.startswith("\x1b"):
                    os.write(c.master, keys.encode())
                else:
                    c.finish(keys)
                c.through(expected)
                c.through(END)

            c.through(b"Loaded project_search")
            c.through(END)
            for i in range(6):
                submit(":ProjectSearch\r", b"Search workspace files")
                submit("sky.stroke", b"28 matches")
                submit("\x11", b"Project Search Results")
                os.write(c.master, b"\x1b")
                dismissed = c.through(b"ink.rs:16:5:") + c.through(END)
                if b"Running..." in dismissed:
                    c.through(b"\x1b[24;1H")
                    c.through(END)
                for row, line in [(3, 13), (2, 12)]:
                    click = f"\x1b[<0;31;{row}M\x1b[<0;31;{row}m".encode()
                    os.write(c.master, click * 2)
                    c.through(f" {line}:5 ".encode())
                    c.through(END)
                c.key(b"q")
                submit(":plugin-reload project_search\r", b"Loaded project_search")
            submit(":plugin-unload project_search\r", b"Unloaded project_search")
            c.finish(":qa!\r")
            c.through(b"\x1b[?1049l")
            end = time.monotonic() + 12
            while time.monotonic() < end:
                if select.select([master], [], [], 0.15)[0]:
                    c.pending += os.read(master, 65536)
                elif proc.poll() is not None:
                    break
            assert termios.tcgetattr(slave) == before
            print("Binary", digest(program.read_bytes()))
            print("Restored", termios.tcgetattr(slave) == before)
            assert proc.wait(timeout=3) == 0
            print(c.pending[-600:].decode(errors="replace"))
            assert b"0 leaks for 0 total leaked bytes" in c.pending
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=5)
            os.close(master)
            os.close(slave)


if __name__ == "__main__":
    check()
