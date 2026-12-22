"""Measure the regular editor and an active picker through real terminal frames."""

from pathlib import Path
import json
import math
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95d"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def picker():
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    program = ROOT / ".work/phase9/release/red-k1"
    worker = program.with_name("red-k1-plugins")
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "list.lua").write_text("""local red=require("red")
red.command{name="Pick",run=function(ctx)
    local rows=red.array()
    for i=1,1000 do rows[i]="Item "..i end
    local result=ctx.ui.pick(rows,{title="Bench"})
    ctx.ui.message("Selected "..result)
end}
""")
        with terminal(program, root, ["--plugin-host", str(worker)]) as (client, _):
            for text, expected in [("plugin-load list.lua", b"Loaded list"), ("Pick", b"Bench")]:
                client.finish(":" + text + "\r")
                client.through(expected)
                client.through(END)
            frames = []
            for i in range(121):
                t = time.perf_counter_ns()
                out = client.key(b"\x1b[B" if i % 2 == 0 else b"\x1b[A")
                frames.append(time.perf_counter_ns() - t)
                if "›".encode() not in out:
                    raise RuntimeError("picker did not repaint selection")
            client.finish("\r")
            client.through(b"Selected Item 2")
            client.through(END)
            client.finish(":q\r")
    samples = frames[20:]
    return dict(
        items=1000,
        selected=2,
        warmups=20,
        samples_ns=samples,
        median_ns=statistics.median(samples),
        p95_ns=sorted(samples)[math.ceil(len(samples) * 0.95) - 1],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["picker"] = picker()
    print("Editor p95", stats["p95_ns"], "ns. Picker p95", stats["picker"]["p95_ns"], "ns")
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    if not stats["passed"]:
        raise SystemExit("motion threshold failed")
