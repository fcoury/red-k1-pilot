"""Check repeated reference lookup and editor teardown on macOS after scoring."""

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

WORK = ROOT / ".work/phase95g10"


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
        shutil.copyfile(ROOT / "reference/plugins/lsp_symbols.lua", p / "lsp_symbols.lua")
        server = p / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g10/server.py").read_text()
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
                "lsp_symbols.lua",
                "--grant-references",
                "lsp_symbols/LspReferences",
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

            c.through(b"Loaded lsp_symbols")
            c.through(END)
            for i in range(6):
                name = "b.rs" if i % 2 == 0 else "a.rs"
                span = dict(start=dict(line=1, character=4), end=dict(line=1, character=5))
                target = dict(range=span, uri=(p / name).as_uri())
                # Alternate automatic, selected and batched cross-file jumps.
                count = (1, 2, 130)[i % 3]
                (p / f"response-{i}").write_text(json.dumps(dict(result=[target] * count)))
                c.finish(":LspReferences\r")
                if count > 1:
                    for j in range(120):
                        panel = c.through(END)
                        if f"{count} references".encode() in panel and b"Loading " not in panel:
                            break
                    else:
                        raise ValueError("no final picker status")
                    os.write(master, b"\r")
                c.through(name.encode())
                c.through(END)
                submit(":plugin-reload lsp_symbols\r", b"Loaded lsp_symbols")
            submit(":plugin-unload lsp_symbols\r", b"Unloaded lsp_symbols")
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
