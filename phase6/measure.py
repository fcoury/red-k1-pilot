"""Time complete motion frames and independently verify the live PTY stream."""

from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import pty
import select
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, WORK, oracle
from cases import workload
from check import executable, snapshot
from freeze import fixed
from harness import HEADER, replay, commitments, compare, sha
from show import OPEN, CLOSE, END, paint


def statistics_ns(times):
    if len(times) != 320:
        raise ValueError("expected 320 motions")
    values = times[20:]
    p95 = sorted(values)[math.ceil(len(values) * 0.95) - 1]
    if p95 <= 0:
        raise ValueError("insufficient clock resolution")
    return dict(
        warmup_ns=times[:20], samples_ns=values, p95_ns=p95, median_ns=statistics.median(values)
    )


def read_until(fd, marker):
    result = bytearray()
    end = time.monotonic() + 8
    while not result.endswith(marker):
        if not select.select([fd], [], [], max(0, end - time.monotonic()))[0]:
            raise TimeoutError(f"waiting for flush, got {result[-200:]!r}")
        chunk = os.read(fd, 65536)
        if not chunk or len(result) > 8 * 1024 * 1024:
            raise ValueError(f"incomplete terminal response {result[-200:]!r}")
        result += chunk
    return bytes(result)


@contextmanager
def terminal(w, h, *args):
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))
        before = termios.tcgetattr(slave)
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            env = dict(
                HOME=d, LANG="en_US.UTF-8", TERM="xterm-256color", TMPDIR=d, PATH="/usr/bin:/bin"
            )
            proc = subprocess.Popen(
                [sys.executable, "-B", HERE / "show.py", *args],
                stdin=slave,
                stdout=slave,
                stderr=slave,
                cwd=d,
                env=env,
            )
            try:
                yield master, slave
                os.write(master, b"\x11")
                if read_until(master, CLOSE) != CLOSE or proc.wait(timeout=5):
                    raise ValueError("preview exit failed")
                if termios.tcgetattr(slave) != before:
                    raise ValueError("terminal settings were not restored")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=5)
    finally:
        os.close(slave)
        os.close(master)


def time_terminal(case, frames):
    _, w, h, _, text, keys = case
    previous = None
    expected = []
    for frame in frames:
        data, previous, _ = paint(frame, previous)
        expected.append(data)
    samples = []
    with terminal(w, h, "--text", text) as (master, _):
        if read_until(master, END) != OPEN + expected[0]:
            raise ValueError("initial screen differs")
        start = time.perf_counter_ns()
        for i, key in enumerate(keys):
            deadline = start + i * 1_000_000_000 // 60
            delay = deadline - time.perf_counter_ns()
            if delay > 0:
                time.sleep(delay / 1e9)
            sent = time.perf_counter_ns()
            os.write(master, key.encode())
            frame = read_until(master, END)
            samples.append(time.perf_counter_ns() - sent)
            if frame != expected[i + 1]:
                raise ValueError(f"terminal motion {i+1} differed")
        duration = time.perf_counter_ns() - start
    if duration < 5_000_000_000:
        raise ValueError("motion test too short")
    return {**statistics_ns(samples), "duration_ns": duration, "matched_flushes": len(expected)}


def main():
    baseline = fixed()
    verified = json.loads((WORK / "verified.json").read_bytes())
    if verified["sources"] != snapshot():
        raise ValueError("unscored source")
    programs = {"rust": oracle("release"), "k1": executable("release")}
    if (
        sha(programs["rust"].read_bytes()) != verified["oracles"]["release"]
        or sha(programs["k1"].read_bytes()) != verified["builds"]["release"]["sha256"]
    ):
        raise ValueError("unscored binary")
    cases = workload()
    stats = {}
    reference = None
    for name, binary in programs.items():
        rows = replay(binary, cases)
        if reference is None:
            reference = rows
        compare(reference, rows)
        if commitments(cases, rows) != baseline["workload"]:
            raise ValueError("motion reference changed")
        samples = [
            fields[12] + (fields[13] << 32) for fields in map(HEADER.unpack_from, rows[0][1][1:])
        ]
        stats[name] = {**statistics_ns(samples), "sha256": sha(binary.read_bytes())}
    stats["pty"] = time_terminal(cases[0], reference[0][1])
    stats["passed"] = all(stats[name]["p95_ns"] < 16_000_000 for name in ("k1", "pty"))
    (WORK / "measurement.json").write_text(json.dumps(stats, indent=2) + "\n")
    for k in ("rust", "k1", "pty"):
        print(k, stats[k]["p95_ns"], "ns p95")
    if not stats["passed"]:
        raise SystemExit("motion gate failed")


if __name__ == "__main__":
    main()
