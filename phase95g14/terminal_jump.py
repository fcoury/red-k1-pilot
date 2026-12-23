"""Inspect raw PTY mouse state on startup, normal exit and termination."""

import json
import os
from pathlib import Path
import runpy
import signal
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g14"
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal
from check import digest


def exercise(program, worker, kind):
    demo = runpy.run_path(str(ROOT / "examples/breadcrumb-jumps/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        args = demo["command"](root, program, worker)[1:]
        if kind == "readonly":
            del args[-3:-1]
        if kind == "no-plugin":
            args = args[-1:]
        authorized = kind in ("jump", "sigterm")
        with terminal(program, root, args, signal_exit=kind == "sigterm") as (client, initial):
            for mode in (1000, 1006):
                assert (f"\x1b[?{mode}h".encode() in initial) == authorized
            if kind == "sigterm":
                os.kill(client.proc.pid, signal.SIGTERM)
            else:
                client.finish(":q\r")
            # Return the same bytes for the independent restoration check.
            tail = client.through(b"\x1b[?1049l")
            client.pending = tail + client.pending
            for mode in (1000, 1006):
                assert (f"\x1b[?{mode}l".encode() in tail) == authorized
        return kind


if __name__ == "__main__":
    verified = json.loads((WORK / "verified.json").read_bytes())["host"]
    results = {}
    for mode, info in verified["builds"].items():
        program = ROOT / ".work/phase9" / mode / "red-k1"
        vm = ROOT / ".work/phase9" / ("debug" if mode == "debug" else "release") / "red-k1-plugins"
        assert digest(program.read_bytes()) == info["sha256"]
        assert digest(vm.read_bytes()) == verified["workers"][vm.parent.name]
        results[mode] = [
            exercise(program, vm, k) for k in ("no-plugin", "readonly", "jump", "sigterm")
        ]
        print(mode, results[mode], flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
