"""Measure a moving cursor with and without an active progress overlay at 60 Hz."""

import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g6"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def active():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "fidget.lua").write_bytes((ROOT / "reference/plugins/fidget.lua").read_bytes())
        (root / "sample.rs").write_text("".join(f"println!({i});\n" for i in range(230)))
        server = root / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g6/server.py").read_text()
        )
        server.chmod(0o700)
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--plugin",
            "fidget.lua",
            "--grant-progress",
            "fidget",
            "--lsp",
            str(server),
            "sample.rs",
        ]

        def publish(i, kind):
            value = dict(kind=kind, title="Indexing")
            tmp = root / "pending"
            tmp.write_text(json.dumps([dict(token="project", value=value)]))
            tmp.replace(root / f"step-{i}")

        with terminal(exe, root, args) as (client, initial):
            publish(0, "begin")
            client.through(b"Indexing")
            client.through(END)
            samples = []
            seen = set()
            start = time.perf_counter_ns()
            line = 1
            for i, key in enumerate(b"j" * 150 + b"k" * 150 + b"j" * 20):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                line += 1 if key == 106 else -1
                before = time.perf_counter_ns()
                os.write(client.master, bytes([key]))
                # A timer can publish an independent frame before this movement.
                frame = client.through(f" {line}:1 ".encode()) + client.through(END)
                samples.append(time.perf_counter_ns() - before)
                seen.update(icon for icon in "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏" if icon.encode() in frame)
            if len(seen) < 2:
                raise ValueError("overlay did not animate")
            publish(1, "end")
            client.through(b"Completed Indexing")
            client.through(END)
            client.finish(":q\r")
    return dict(
        warmups=20,
        positions=len(samples),
        frames=len(seen),
        samples_ns=samples[20:],
        median_ns=statistics.median(samples[20:]),
        p95_ns=sorted(samples[20:])[284],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["active"] = active()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("p95 in ns. Ordinary", stats["p95_ns"], "active", stats["active"]["p95_ns"])
    if not stats["passed"] or not 0 < stats["active"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
