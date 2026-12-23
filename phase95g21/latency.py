"""Measure actual query echo and history keys to visible text separately."""

from pathlib import Path
import json
import re
import runpy
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g21"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def picker(program, vm):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    demo = runpy.run_path(str(ROOT / "examples/query-history/preview.py"))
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
            expect(b"/ " + placeholder + b" ", client.key(b"\x7f" * 6))
            recalls = {"older": [], "newer": []}
            for i in range(25):
                for direction, key, text in (
                    ("older", b"\x08", b"stroke"),
                    ("newer", b"\x0c", placeholder),
                ):
                    start = time.perf_counter_ns()
                    expect(b"/ " + text + b" ", client.key(key))
                    recalls[direction].append(time.perf_counter_ns() - start)
                    if direction == "older":
                        expect(b"4 matches")
            expect(b"4 matches", client.key(b"\x08"))
            expect(b"8:12", client.key(b"\r"))
            client.finish(":qa!\r")
    samples = echoes[20:]
    return dict(
        warmups=20,
        echo_ns=samples,
        median_ns=statistics.median(samples),
        p95_ns=sorted(samples)[94],
        settled_ns=complete,
        recall_warmups=5,
        recall_ns={axis: values[5:] for axis, values in recalls.items()},
        older_p95_ns=sorted(recalls["older"][5:])[18],
        newer_p95_ns=sorted(recalls["newer"][5:])[18],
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
        "cursor, echo, finished search older and newer (ns)",
        data["p95_ns"],
        data["picker"]["p95_ns"],
        data["picker"]["settled_ns"],
        data["picker"]["older_p95_ns"],
        data["picker"]["newer_p95_ns"],
    )
    if not data["passed"]:
        raise SystemExit("motion threshold failed")
