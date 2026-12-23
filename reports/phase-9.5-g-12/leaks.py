"""Check repeated file bar publication and editor teardown on macOS after scoring."""

import json
import os
from pathlib import Path
import pty
import select
import shutil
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

WORK = ROOT / ".work/phase95g12"


def check():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        p = Path(d)
        configure(p, "wrap=false")
        (p / "library").mkdir()
        (p / "examples").mkdir()
        (p / "library/a.rs").write_text("abc\n    def\n        ghi\n")
        (p / "examples/b.rs").write_text("other\n    bbb\n")
        master, slave = pty.openpty()
        size(slave, 80, 24)
        before = termios.tcgetattr(slave)
        program = ROOT / ".work/phase9/release/red-k1"
        worker = program.with_name("red-k1-plugins")
        data = json.loads((WORK / "verified.json").read_bytes())["host"]
        assert digest(program.read_bytes()) == data["builds"]["release"]["sha256"]
        assert digest(worker.read_bytes()) == data["workers"]["release"]
        shutil.copyfile(ROOT / "reference/plugins/barbecue.lua", p / "barbecue.lua")
        proc = subprocess.Popen(
            [
                "/usr/bin/leaks",
                "-q",
                "--noContent",
                "--atExit",
                "--",
                program,
                "--plugin-host",
                str(worker),
                "--plugin",
                "barbecue.lua",
                "--grant-breadcrumbs",
                "barbecue",
                "library/a.rs",
                "examples/b.rs",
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

            c.through(b"library")
            c.through(END)
            for i in range(6):
                submit(":bn\r", b"examples" if i % 2 == 0 else b"library")
                submit(":plugin-reload barbecue\r", b"Loaded barbecue")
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
