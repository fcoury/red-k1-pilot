"""Measure cursor response and click latency with the original breadcrumb active."""

import json
from pathlib import Path
import runpy
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g14"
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
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g13/server.py").read_text()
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
            "--grant-breadcrumb-symbols",
            "barbecue",
            "--grant-breadcrumb-jumps",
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
                    if seen and label in out:
                        bars.append(time.perf_counter_ns() - before)
                        break
                    out = client.through(END)
                else:
                    raise ValueError("missing cursor or label")
            if len(cursor) != 320 or len(bars) != 320 or (root / "request-2").exists():
                raise ValueError("unexpected motion or request count")
            client.finish(":q\r")

    return dict(
        warmups=20,
        cursor_ns=cursor[20:],
        bar_ns=bars[20:],
        bar_p95_ns=sorted(bars[20:])[284],
        median_ns=statistics.median(cursor[20:]),
        p95_ns=sorted(cursor[20:])[284],
    )


def clicks(program=ROOT / ".work/phase9/release/red-k1"):
    from pty_checks import terminal, END

    demo = runpy.run_path(str(ROOT / "examples/breadcrumb-jumps/preview.py"))
    prefix = "src   scene.rs   canvas  󰆼 "
    press = f"\x1b[<0;{len(prefix)+1};1M".encode()
    elapsed = []
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        args = demo["command"](root, program, program.with_name("red-k1-plugins"))
        with terminal(program, root, args[1:]) as (client, initial):

            def trail(word):
                # Body text also contains every symbol name. Wait for a
                # completed bar frame before starting the next iteration.
                while True:
                    frame = client.through(END)
                    if b"scene.rs" in frame and b" canvas" in frame and word in frame:
                        return

            trail(b" canvas")
            for _ in range(120):
                client.finish("7G")
                trail(b" stroke")
                start = time.perf_counter_ns()
                frame = client.key(press)
                while b" 4:10 " not in frame:
                    frame = client.through(END)
                elapsed.append(time.perf_counter_ns() - start)
                if b" canvas" not in frame or b" Brush" not in frame:
                    trail(b" Brush")
                client.key(press[:-1] + b"m")
            client.finish(":q\r")
    return dict(warmups=20, click_ns=elapsed[20:], p95_ns=sorted(elapsed[20:])[94])


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["chain"] = chain()
    stats["press"] = clicks()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(
        "p95 in ns. Ordinary",
        stats["p95_ns"],
        "cursor",
        stats["chain"]["p95_ns"],
        "click",
        stats["press"]["p95_ns"],
        "bar",
        stats["chain"]["bar_p95_ns"],
    )
    if not stats["passed"] or not 0 < stats["chain"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
