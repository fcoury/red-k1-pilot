"""Direct native PTY checks for restoration, event boundaries, paste and motion latency."""

from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import pty
import select
import signal
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import binary, verify_binaries
from freeze import fixed
from terminal import ROOT, WORK, environment, configure

END = b"\x1b[?2026l"


def size(fd, w, h):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))


class Client:
    def __init__(self, master, slave, proc):
        self.master, self.slave, self.proc = master, slave, proc
        self.pending = b""

    def through(self, marker, timeout=6):
        deadline = time.monotonic() + timeout
        while marker not in self.pending:
            if not select.select([self.master], [], [], max(0, deadline - time.monotonic()))[0]:
                raise TimeoutError(
                    f"no {marker!r}, status {self.proc.poll()}, tail {self.pending[-260:]!r}"
                )
            chunk = os.read(self.master, 65536)
            if not chunk or len(self.pending) > 8 * 1024 * 1024:
                raise ValueError("missing frame")
            self.pending += chunk
        head, _, self.pending = self.pending.partition(marker)
        return head + marker

    def key(self, data):
        os.write(self.master, data)
        return self.through(END)

    def type(self, text):
        for ch in text:
            self.key(ch.encode())

    def finish(self, keys):
        self.type(keys[:-1])
        os.write(self.master, keys[-1].encode())


@contextmanager
def terminal(program, root, args, config="wrap = false", signal_exit=False, before_exec=None):
    configure(root, config)
    master, slave = pty.openpty()
    try:
        size(slave, 80, 24)
        previous = termios.tcgetattr(slave)
        proc = subprocess.Popen(
            [program, *args],
            stdin=slave,
            stdout=slave,
            stderr=slave,
            cwd=root,
            env=environment(root),
            preexec_fn=before_exec,
        )
        try:
            client = Client(master, slave, proc)
            initial = client.through(END)
            if b"\x1b[?1049h" not in initial or b"\x1b[?2004h" not in initial:
                raise ValueError("no alternate screen or bracketed paste")
            if termios.tcgetattr(slave)[3] & (termios.ICANON | termios.ECHO):
                raise ValueError("terminal did not enter raw mode")
            yield client, initial
            tail = client.through(b"\x1b[?1049l")
            if b"\x1b[?2004l" not in tail or b"\x1b[?25h" not in tail:
                raise ValueError(f"missing restoration {tail[-180:]!r}")
            status = proc.wait(timeout=5)
            if status != 0 and not signal_exit:
                raise ValueError(f"exit {status}")
            if termios.tcgetattr(slave) != previous:
                raise ValueError("terminal flags changed on exit")
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
    finally:
        os.close(slave)
        os.close(master)


def safety(program):
    results = []
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        path = root / "copy.k1"
        original = (ROOT / "src/editor.k1").read_bytes()
        path.write_bytes(original)
        with terminal(program, root, ["copy.k1"]) as (t, _):
            t.type("i// edited in K1\r\x1b")
            t.finish(":wq\r")
        written = path.read_bytes()
        if written != b"// edited in K1\n" + original:
            raise ValueError(f"source changed unexpectedly {written[:80]!r}")
        with terminal(program, root, ["copy.k1"]) as (t, start):
            if b"edited in K1" not in start:
                raise ValueError("reopened text missing")
            t.finish(":q\r")
        results.append("source copy edited, saved and reopened")
        path.write_bytes(b"end\n")
        with terminal(program, root, ["copy.k1"]) as (t, _):
            t.key(b"i")
            t.key(b"\x1b[200~hello\r\n:wq\rworld\x1b[201~")
            t.key(b"\x1b")
            t.type("u\x12")
            t.finish(":wq\r")
        if path.read_bytes() != b"hello\n:wq\nworldend\n":
            raise ValueError("paste or redo changed bytes")
        results.append("bracketed paste, CR normalization and replay")
        path.write_bytes(b"end\n")
        with terminal(program, root, ["copy.k1"]) as (t, _):
            t.key(b"i")
            t.key(b"\x1b[200~sample\ntext\x1b[201~")
            t.type("\x1bu")
            t.finish(":wq\r")
        if path.read_bytes() != b"end\n":
            raise ValueError("paste did not undo in one step")
        results.append("one-step paste undo")
        with terminal(program, root, ["copy.k1"]) as (t, _):
            t.key(b"\x1b[C")
            t.key(b"\x1b[D")
            t.key(b"i")
            t.key(b"\xff")
            t.type("éX")
            t.key(b"\x7f")
            t.key(b"\x1b")
            t.type(":bad\x1b")
            t.finish(":wq\r")
        if path.read_bytes() != "éend\n".encode():
            raise ValueError("input decoder")
        results.append("arrows, invalid bytes, Unicode, backspace and command cancel")
        for sig in [signal.SIGTERM, signal.SIGINT, signal.SIGHUP]:
            with terminal(program, root, ["copy.k1"], signal_exit=True) as (t, _):
                t.type("iunsaved")
                t.proc.send_signal(sig)
            if path.read_bytes() != "éend\n".encode():
                raise ValueError("signal wrote edits")
            results.append(f"{sig.name} restoration")
        with terminal(program, root, ["copy.k1"]) as (t, _):
            size(t.slave, 92, 30)
            t.proc.send_signal(signal.SIGWINCH)
            t.through(END)
            for _ in range(2049):
                t.key(b"l")
                t.key(b"h")
            t.type("iZ\x1b")
            t.finish(":wq\r")
        if path.read_bytes() != "Zéend\n".encode():
            raise ValueError("session limit")
        results.append("resize and continued editing after 4098 motions")
    return results


def measure(program):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "motion.txt").write_text(
            "".join(f"    let value_{i} = buffer.line({i});\n" for i in range(230))
        )
        with terminal(program, root, ["motion.txt"]) as (t, initial):
            samples = []
            line = top = 0
            started = time.perf_counter_ns()
            for i, key in enumerate(b"j" * 150 + b"k" * 150 + b"j" * 20):
                target = started + i * 1_000_000_000 // 60
                wait = (target - time.perf_counter_ns()) / 1e9
                if wait > 0:
                    time.sleep(wait)
                sent = time.perf_counter_ns()
                data = t.key(bytes([key]))
                samples.append(time.perf_counter_ns() - sent)
                # The screen has 22 text rows, a three-line margin, and
                # a six-cell gutter on this document. A flush alone could
                # just be an ignored key or an unchanged cursor.
                line += 1 if key == ord("j") else -1
                top = min(max(top, line - 18), max(0, line - 3))
                caret = f"\x1b[{line-top+1};7H".encode()
                if f" {line+1}:1 ".encode() not in data or not data.endswith(caret + END):
                    raise ValueError(f"missing or incorrect vertical motion at event {i + 1}")
                if i == 0 and len(data) >= len(initial):
                    raise ValueError("first movement repainted the whole screen")
            duration = time.perf_counter_ns() - started
            t.finish(":q\r")
    values = samples[20:]
    p95 = sorted(values)[math.ceil(len(values) * 0.95) - 1]
    return dict(
        warmup_ns=samples[:20],
        samples_ns=values,
        p95_ns=p95,
        median_ns=statistics.median(values),
        duration_ns=duration,
        checked_moves=len(samples),
        passed=0 < p95 < 16_000_000 and duration >= 5_000_000_000,
    )


if __name__ == "__main__":
    fixed()
    verified = json.loads((WORK / "verified.json").read_bytes())
    verify_binaries(verified)
    report = {mode: safety(binary(mode)) for mode in ("debug", "release", "asan")}
    report["motion"] = measure(binary("release"))
    verify_binaries(verified)
    (WORK / "pty.json").write_text(json.dumps(report, indent=2) + "\n")
    print("native p95", report["motion"]["p95_ns"], "ns")
    if not report["motion"]["passed"]:
        raise SystemExit("motion gate failed")
