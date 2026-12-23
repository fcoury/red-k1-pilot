"""Inspect the complete synchronized output of a rapid terminal resize."""

from pathlib import Path
import re
import runpy
import signal
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g14"
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal, size, END


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def direct(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/breadcrumb-jumps/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        args = demo["command"](root, exe, vm)[1:]
        with terminal(exe, root, args) as (client, initial):
            client.finish("7G")
            client.through(b" stroke")
            client.through(END)
            for i in range(30):
                width = 79 if i % 2 == 0 else 80
                for cols in (51, width):
                    size(client.slave, cols, 24)
                    client.proc.send_signal(signal.SIGWINCH)
                    if cols == 51:
                        time.sleep((i % 5) / 1000)
                for _ in range(20):
                    frame = client.through(END)
                    if b"\x1b[23;1H" not in frame:
                        continue
                    status = frame.split(b"\x1b[23;1H")[-1].split(b"\x1b[24;1H")[0]
                    text = re.sub(
                        rb"\x1b\[[0-9;:?]*[ -/]*[@-~]", b"", status.split(b"\x1b[23;")[0]
                    ).decode()
                    require("7:1" in text, "wrong position in completed PTY frame")
                    if len(text) == width:
                        require(b" stroke" in frame, "missing symbol in completed PTY frame")
                        break
                else:
                    raise ValueError("no final width")
            client.finish(":q\r")
    return 30


if __name__ == "__main__":
    print(direct(Path(sys.argv[1]), Path(sys.argv[2])), "completed PTY frames")
