"""Measure cursor response with independent cursors on one shared outline."""

import json
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g16"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def chain():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "barbecue.lua").write_bytes((ROOT / "reference/plugins/barbecue.lua").read_bytes())
        (root / "src").mkdir()
        (root / "src/scan.rs").write_text("fn main() {}\n" * 170)
        # Independent replies let us hold the second startup request until
        # the file-only row has actually appeared.
        server = root / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g16/server.py").read_text()
        )
        server.chmod(0o700)
        results = []
        for i in range(170):
            pos = dict(start=dict(line=i, character=0), end=dict(line=i, character=12))
            results.append(dict(name=f"Scope{i:03d}", kind=12, range=pos, selectionRange=pos))
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--plugin",
            "barbecue.lua",
            "--grant-breadcrumbs",
            "barbecue",
            "--grant-split-breadcrumbs",
            "barbecue",
            "--grant-split-symbols",
            "barbecue",
            "--lsp",
            str(server),
            "src/scan.rs",
        ]
        with terminal(exe, root, args) as (client, initial):
            bar = "".encode()
            if bar not in initial:
                client.through(bar)
                client.through(END)
            (root / "response-0").write_text('{"result":[]}')
            tmp = root / "out"
            tmp.write_text(json.dumps(dict(result=results)))
            tmp.replace(root / "response-1")
            client.through(b"Scope000")
            client.through(END)
            client.finish(":vsplit\r")
            for _ in range(20):
                if client.through(END).count(b"Scope000") == 2:
                    break
            else:
                raise ValueError("no shared trail")
            cursor = []
            bars = []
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
                label = f"Scope{line-1:03d}".encode()
                seen = False
                for _ in range(40):
                    if marker in out and not seen:
                        cursor.append(time.perf_counter_ns() - before)
                        seen = True
                    if (
                        seen
                        and b"Scope000" in out
                        and label in out
                        and (label != b"Scope000" or out.count(label) == 2)
                    ):
                        bars.append(time.perf_counter_ns() - before)
                        break
                    out = client.through(END)
                else:
                    raise ValueError("missing cursor or label")
            if len(cursor) != 320 or len(bars) != 320 or (root / "request-2").exists():
                raise ValueError("unexpected motion or request count")
            client.finish(":qa!\r")

    return dict(
        warmups=20,
        cursor_ns=cursor[20:],
        bar_ns=bars[20:],
        bar_p95_ns=sorted(bars[20:])[284],
        median_ns=statistics.median(cursor[20:]),
        p95_ns=sorted(cursor[20:])[284],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["chain"] = chain()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(
        "p95 in ns. Ordinary",
        stats["p95_ns"],
        "cursor",
        stats["chain"]["p95_ns"],
        "bar",
        stats["chain"]["bar_p95_ns"],
    )
    if not stats["passed"] or not 0 < stats["chain"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
