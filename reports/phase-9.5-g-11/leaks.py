"""Check repeated inlay refreshes and editor teardown on macOS after scoring."""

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

WORK = ROOT / ".work/phase95g11"


def check():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        p = Path(d)
        configure(p, "wrap=false")
        (p / "a.rs").write_text("abc\n    def\n        ghi\n")
        (p / "b.rs").write_text("other\n    bbb\n")
        master, slave = pty.openpty()
        size(slave, 80, 24)
        before = termios.tcgetattr(slave)
        program = ROOT / ".work/phase9/release/red-k1"
        worker = program.with_name("red-k1-plugins")
        data = json.loads((WORK / "verified.json").read_bytes())["host"]
        assert digest(program.read_bytes()) == data["builds"]["release"]["sha256"]
        assert digest(worker.read_bytes()) == data["workers"]["release"]
        shutil.copyfile(ROOT / "reference/plugins/inlay_hints.lua", p / "inlay_hints.lua")
        server = p / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g11/server.py").read_text()
        )
        server.chmod(0o700)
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
                "inlay_hints.lua",
                "--grant-inlay-hints",
                "inlay_hints",
                "--lsp",
                str(server),
                "a.rs",
                "b.rs",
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

            for i in range(7):
                if i:
                    submit(":plugin-reload inlay_hints\r", b"Loaded inlay_hints")
                else:
                    c.through(b"Loaded inlay_hints")
                    c.through(END)
                # Publish a unique label from each activation. Keep the
                # final request outstanding when the owner unloads.
                deadline = time.monotonic() + 5
                while not (p / f"request-{i}").is_file():
                    if time.monotonic() > deadline:
                        raise ValueError("no inlay request")
                    time.sleep(0.01)
                if i == 6:
                    break
                label = f"round{i}"
                value = dict(position=dict(line=1, character=4), kind=1, label=label)
                gate = p / "send"
                gate.write_text(json.dumps(dict(result=[value] * 24)))
                gate.replace(p / f"response-{i}")
                c.through(f"=> {label}".encode())
                c.through(END)
            submit(":plugin-unload inlay_hints\r", b"Unloaded inlay_hints")
            last = json.loads((p / "request-6").read_text())
            deadline = time.monotonic() + 3
            while not (p / f"cancel-{last['id']}").exists():
                if time.monotonic() > deadline:
                    raise ValueError("missing cancellation")
                time.sleep(0.01)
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
