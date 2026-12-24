"""Measure actual query echo and Ctrl-E and F6 to settled results separately."""

from pathlib import Path
import json
import re
import runpy
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g30"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def picker(program, vm):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    demo = runpy.run_path(str(ROOT / "examples/search-combined/preview.py"))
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
            for i, key in enumerate((b"sky.stroke" + b"\x7f" * 10) * 6):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                query = query[:-1] if key == 127 else query + bytes([key])
                before = time.perf_counter_ns()
                frame = client.key(bytes([key]))
                expect(b"/ " + (query or placeholder) + b" ", frame)
                echoes.append(time.perf_counter_ns() - before)
            before = time.perf_counter_ns()
            frame = client.key(b"sky.stroke")
            expect(b"0 matches", frame)
            complete = time.perf_counter_ns() - before
            toggles = {"combined": [], "reset": []}
            for _ in range(25):
                for mode, count in (("combined", b"3 matches"), ("reset", b"0 matches")):
                    before = time.perf_counter_ns()
                    expect(count, client.key(b"\x05" if mode == "combined" else b"\x1b[17~"))
                    toggles[mode].append(time.perf_counter_ns() - before)
            expect(b"3 matches", client.key(b"\x05"))
            expect(b" 3:8 ", client.key(b"\r"))
            client.finish(":qa!\r")
    samples = echoes[20:]
    return dict(
        warmups=20,
        echo_ns=samples,
        median_ns=statistics.median(samples),
        p95_ns=sorted(samples)[94],
        settled_ns=complete,
        toggle_warmups=5,
        toggle_ns={axis: values[5:] for axis, values in toggles.items()},
        combined_p95_ns=sorted(toggles["combined"][5:])[18],
        reset_p95_ns=sorted(toggles["reset"][5:])[18],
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
        "cursor, echo, finished search combined and reset (ns)",
        data["p95_ns"],
        data["picker"]["p95_ns"],
        data["picker"]["settled_ns"],
        data["picker"]["combined_p95_ns"],
        data["picker"]["reset_p95_ns"],
    )
    if not data["passed"]:
        raise SystemExit("motion threshold failed")
