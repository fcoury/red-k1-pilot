"""Measure cursor response and the subsequent repaint by the granted Lua owner."""

import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g5"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def guides():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        filename = "indent_guides.lua"
        (root / filename).write_bytes((ROOT / "reference/plugins" / filename).read_bytes())
        (root / "doc.txt").write_text("root\n    one\n        two\n    three\n" * 55)
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--grant-viewport",
            "indent_guides",
            "--plugin",
            filename,
            "doc.txt",
        ]
        with terminal(exe, root, args) as (client, initial):
            bar = "│".encode()
            if bar not in initial:
                client.through(bar)
                client.through(END)
            cursor = []
            paint = []
            start = time.perf_counter_ns()
            line = 1
            for i, key in enumerate(b"j" * 150 + b"k" * 150 + b"j" * 20):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                line += 1 if key == 106 else -1
                before = time.perf_counter_ns()
                out = client.key(bytes([key]))
                if f" {line}:1 ".encode() not in out:
                    raise ValueError(f"missed movement {i+1}")
                cursor.append(time.perf_counter_ns() - before)
                if bar not in out:
                    client.through(bar)
                    client.through(END)
                paint.append(time.perf_counter_ns() - before)
            client.finish(":q\r")

    return dict(
        warmups=20,
        cursor_ns=cursor[20:],
        paint_ns=paint[20:],
        median_ns=statistics.median(cursor[20:]),
        p95_ns=sorted(cursor[20:])[284],
        paint_p95_ns=sorted(paint[20:])[284],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["guides"] = guides()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(
        "p95 in ns. Ordinary",
        stats["p95_ns"],
        "cursor",
        stats["guides"]["p95_ns"],
        "paint",
        stats["guides"]["paint_p95_ns"],
    )
    if not stats["passed"] or not 0 < stats["guides"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
