"""Measure cursor response with hints painted in a stable viewport."""

import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g11"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def inlay():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        filename = "inlay_hints.lua"
        (root / filename).write_bytes((ROOT / "reference/plugins" / filename).read_bytes())
        (root / "sample.rs").write_text("let n = 42;\n" * 10)
        server = root / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "examples/inlay-hints/server.py").read_text()
        )
        server.chmod(0o700)
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--grant-inlay-hints",
            "inlay_hints",
            "--plugin",
            filename,
            "--lsp",
            str(server),
            "sample.rs",
        ]
        with terminal(exe, root, args) as (client, initial):
            bar = b"=> i32"
            if bar not in initial:
                client.through(bar)
                client.through(END)
            cursor = []
            start = time.perf_counter_ns()
            line = 1
            for i, key in enumerate((b"j" * 8 + b"k" * 8) * 20):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                line += 1 if key == 106 else -1
                before = time.perf_counter_ns()
                out = client.key(bytes([key]))
                if f" {line}:1 ".encode() not in out:
                    raise ValueError(f"missed movement {i+1}")
                cursor.append(time.perf_counter_ns() - before)
            client.finish(":q\r")

    return dict(
        warmups=20,
        cursor_ns=cursor[20:],
        median_ns=statistics.median(cursor[20:]),
        p95_ns=sorted(cursor[20:])[284],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["inlay"] = inlay()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(
        "p95 in ns. Ordinary",
        stats["p95_ns"],
        "cursor",
        stats["inlay"]["p95_ns"],
    )
    if not stats["passed"] or not 0 < stats["inlay"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
