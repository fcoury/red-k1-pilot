"""Measure wheel to changed viewport and Enter to the corresponding visible destination."""

from pathlib import Path
import json
import re
import runpy
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g27"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def picker(program, vm):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    demo = runpy.run_path(str(ROOT / "examples/panel-wheel/preview.py"))
    with tempfile.TemporaryDirectory(prefix="", dir="/private/tmp") as d:
        root = Path(d)
        demo["prepare"](root)
        with terminal(program, root, demo["command"](program, vm)[1:]) as (client, initial):

            def expect(text, frame=b""):
                for _ in range(100):
                    if text in re.sub(rb"\x1b\[[0-9;?]*m", b"", frame):
                        return frame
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
            expect(b"240 matches", frame)
            complete = time.perf_counter_ns() - before
            before = time.perf_counter_ns()
            expect(b"Project Search Results", client.key(b"\x11"))
            exported = time.perf_counter_ns() - before
            dismissed = expect(b"ink.rs:16:5:", client.key(b"\x1b"))
            # The picker can disappear one frame before its command retires.
            if b"Running..." in dismissed:
                expect(b"\x1b[24;1H" + b" " * 80)
            movements = []
            openings = []
            start = time.perf_counter_ns()
            for i in range(50):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                # The first downward notch puts line 15 at the top and selects
                # line 18. Further notches move both by three rows.
                first = 15 + i * 3
                chosen = first + 3
                before = time.perf_counter_ns()
                frame = client.key(b"\x1b[<65;33;6M")
                for _ in range(20):
                    if f"ink.rs:{first}:5:".encode() in frame and re.search(
                        rb"48;2;96;96;101m[^\x1b]*" + re.escape(f"ink.rs:{chosen}:5:".encode()),
                        frame,
                    ):
                        break
                    frame = client.through(END)
                else:
                    raise ValueError("wheel failed to reach the terminal")
                movements.append(time.perf_counter_ns() - before)
                before = time.perf_counter_ns()
                expect(f" {chosen}:5 ".encode(), client.key(b"\r"))
                openings.append(time.perf_counter_ns() - before)
            client.key(b"q")
            client.finish(":qa!\r")
    samples = echoes[20:]
    return dict(
        warmups=20,
        echo_ns=samples,
        median_ns=statistics.median(samples),
        p95_ns=sorted(samples)[94],
        settled_ns=complete,
        export_ns=exported,
        move_warmups=10,
        move_ns=movements[10:],
        activation_ns=openings[10:],
        activation_p95_ns=sorted(openings[10:])[37],
        move_p95_ns=sorted(movements[10:])[37],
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
        "cursor, echo, finished search, export, wheel and Enter (ns)",
        data["p95_ns"],
        data["picker"]["p95_ns"],
        data["picker"]["settled_ns"],
        data["picker"]["export_ns"],
        data["picker"]["move_p95_ns"],
        data["picker"]["activation_p95_ns"],
    )
    if not data["passed"]:
        raise SystemExit("motion threshold failed")
