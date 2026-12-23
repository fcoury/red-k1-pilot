"""Measure actual query echo and both shortcuts to the destination separately."""

from pathlib import Path
import json
import re
import runpy
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g20"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def picker(program, vm):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    demo = runpy.run_path(str(ROOT / "examples/split-result/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with terminal(program, root, demo["command"](program, vm)[1:]) as (client, initial):

            def expect(text, frame=b""):
                for _ in range(100):
                    if text in re.sub(rb"\x1b\[[0-9;?]*m", b"", frame):
                        return
                    frame = client.through(END)
                raise ValueError("missing project picker update")

            expect(b"Loaded project_search", initial)
            client.finish(":ProjectSearch\r")
            placeholder = b"Search workspace files"
            expect(placeholder)
            echoes = []
            query = b""
            start = time.perf_counter_ns()
            for i, key in enumerate((b"stroke" + b"\x7f" * 6) * 10):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                query = query[:-1] if key == 127 else query + bytes([key])
                before = time.perf_counter_ns()
                frame = client.key(bytes([key]))
                expect(b"/ " + (query or placeholder) + b" ", frame)
                echoes.append(time.perf_counter_ns() - before)
            before = time.perf_counter_ns()
            frame = client.key(b"stroke")
            expect(b"4 matches", frame)
            complete = time.perf_counter_ns() - before
            opens = {"horizontal": [], "vertical": []}
            for i in range(50):
                if i:
                    client.finish(":close\r")
                    expect(b"main.rs")
                    client.finish(":ProjectSearch\r")
                    expect(placeholder)
                    expect(b"4 matches", client.key(b"stroke"))
                axis, key = ("vertical", b"\x16") if i % 2 else ("horizontal", b"\x13")
                start = time.perf_counter_ns()
                frame = client.key(key)
                for _ in range(40):
                    if b"canvas.rs" in frame and b"8:12 [2/2]" in frame:
                        break
                    frame = client.through(END)
                else:
                    raise ValueError("wrong selected result")
                opens[axis].append(time.perf_counter_ns() - start)
            client.finish(":qa!\r")
    samples = echoes[20:]
    return dict(
        warmups=20,
        echo_ns=samples,
        median_ns=statistics.median(samples),
        p95_ns=sorted(samples)[94],
        settled_ns=complete,
        open_warmups=5,
        open_ns={axis: values[5:] for axis, values in opens.items()},
        horizontal_p95_ns=sorted(opens["horizontal"][5:])[18],
        vertical_p95_ns=sorted(opens["vertical"][5:])[18],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    data = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    data["ordered_callbacks"] = 320
    data["picker"] = picker(
        ROOT / ".work/phase9/release/red-k1", ROOT / ".work/phase9/release/red-k1-plugins"
    )
    (WORK / "motion.json").write_text(json.dumps(data, indent=2) + "\n")
    print(
        "cursor, echo, finished search horizontal and vertical (ns)",
        data["p95_ns"],
        data["picker"]["p95_ns"],
        data["picker"]["settled_ns"],
        data["picker"]["horizontal_p95_ns"],
        data["picker"]["vertical_p95_ns"],
    )
    if not data["passed"]:
        raise SystemExit("motion threshold failed")
