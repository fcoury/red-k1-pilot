"""Measure repaint latency with the previous workload and a live in-buffer search."""

from pathlib import Path
import json
import math
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g2"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def navigation():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "cool_search.lua").write_bytes(
            (ROOT / "reference/plugins/cool_search.lua").read_bytes()
        )
        (root / "hits.txt").write_text("needle in a haystack\n" * 10000)
        with terminal(
            exe, root, ["--plugin-host", str(exe.with_name("red-k1-plugins")), "hits.txt"]
        ) as (client, _):
            client.finish(":plugin-load cool_search.lua\r")
            client.through(b"Loaded cool_search")
            client.through(END)
            client.type("/needle")
            client.key(b"\r")
            start = time.perf_counter_ns()
            samples = []
            for i in range(120):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                out = client.key(b"n")
                samples.append(time.perf_counter_ns() - before)
                if f" {i+3}:1 ".encode() not in out or b"48;2;90;48;52" not in out:
                    raise ValueError(f"missing active match at step {i}")
            client.finish(":q\r")
    values = samples[20:]
    return dict(
        matches=10000,
        warmups=20,
        samples_ns=values,
        median_ns=statistics.median(values),
        p95_ns=sorted(values)[math.ceil(0.95 * len(values)) - 1],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["search"] = navigation()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("Editor p95", stats["p95_ns"], "ns. Search p95", stats["search"]["p95_ns"], "ns")
    if not stats["passed"] or not 0 < stats["search"]["p95_ns"] < 16_000_000:
        raise SystemExit("latency threshold failed")
