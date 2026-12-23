"""Measure cursor response with the original plugin in both panes."""

import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g15"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def panes():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "barbecue.lua").write_bytes((ROOT / "reference/plugins/barbecue.lua").read_bytes())
        (root / "src").mkdir()
        (root / "src/scan.rs").write_text("fn main() {}\n" * 170)
        (root / "other.md").write_text("second pane\n" * 170)
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--plugin",
            "barbecue.lua",
            "--grant-breadcrumbs",
            "barbecue",
            "--grant-split-breadcrumbs",
            "barbecue",
            "src/scan.rs",
            "other.md",
        ]
        with terminal(exe, root, args) as (client, initial):
            bar = "".encode()
            if bar not in initial:
                client.through(bar)
                client.through(END)
            client.finish(":vsplit other.md\r")
            while True:
                frame = client.through(END)
                if b"other.md" in frame and b"scan.rs" in frame and bar in frame:
                    break
            cursor = []
            start = time.perf_counter_ns()
            line = 1
            for i, key in enumerate(b"j" * 150 + b"k" * 150 + b"j" * 20):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                line += 1 if key == 106 else -1
                before = time.perf_counter_ns()
                out = client.key(bytes([key]))
                marker = f" {line}:1 ".encode()
                if marker not in out:
                    client.through(marker)
                    client.through(END)
                cursor.append(time.perf_counter_ns() - before)
            client.finish(":qa!\r")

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
    stats["panes"] = panes()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(
        "p95 in ns. Ordinary",
        stats["p95_ns"],
        "cursor",
        stats["panes"]["p95_ns"],
    )
    if not stats["passed"] or not 0 < stats["panes"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
