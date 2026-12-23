"""Check repeated cross-pane actions and editor teardown on macOS after scoring."""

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

WORK = ROOT / ".work/phase95g17"


def check():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        p = Path(d)
        demo = runpy.run_path(str(ROOT / "examples/split-jumps/preview.py"))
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
                *demo["command"](p, program, worker),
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
                c.finish(keys)
                c.through(expected)
                c.through(END)

            def bar(label, row=1, frame=b""):
                marker = f"\x1b[{row};1H".encode()
                end = f"\x1b[{row+1};1H".encode()
                while True:
                    if marker in frame:
                        header = frame.split(marker, 1)[1].split(end, 1)[0]
                        if label in header and "".encode() in header:
                            return
                    frame = c.through(END)

            def click(x, y, pane):
                button = f"\x1b[<0;{x};{y}".encode()
                frame = c.key(button + b"M")
                while f"4:10 [{pane}/2]".encode() not in frame:
                    frame = c.through(END)
                bar(b" Brush" if pane == 1 else b" Color", y, frame)
                c.key(button + b"m")

            bar(b" canvas")
            for _ in range(6):
                c.finish("11G")
                bar(b" clear")
                c.finish(":split src/palette.rs\r")
                bar(b" palette", 12)
                c.finish("7G")
                bar(b" blend", 12)
                click(33, 1, 1)
                click(35, 12, 2)
                submit(":plugin-reload barbecue\r", b"Loaded barbecue")
                c.finish("11G")
                bar(b" invert", 12)
                submit(":close\r", b"canvas.rs")
            submit(":plugin-unload barbecue\r", b"Unloaded barbecue")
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
