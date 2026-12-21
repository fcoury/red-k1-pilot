"""Measure keypress to flush with syntax colors enabled on the native path."""

import json
import math
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "phase7"))
from pty_checks import terminal, END, WORK as HOST_WORK
import tempfile


def measure(program):
    with tempfile.TemporaryDirectory(dir=HOST_WORK) as d:
        workspace = Path(d)
        (workspace / "motion.rs").write_text(
            "".join(f"    let value_{i} = buffer.line({i});\n" for i in range(230))
        )
        with terminal(program, workspace, ["motion.rs"]) as (client, initial):
            if b"38;2;229;102;107" not in initial:
                raise ValueError("missing keyword style")
            samples = []
            line = top = 0
            start = time.perf_counter_ns()
            for i, k in enumerate(b"j" * 150 + b"k" * 150 + b"j" * 20):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                output = client.key(bytes([k]))
                samples.append(time.perf_counter_ns() - before)
                line += 1 if k == 106 else -1
                top = min(max(top, line - 18), max(0, line - 3))
                if (
                    not output.endswith(f"\x1b[{line-top+1};7H".encode() + END)
                    or f" {line+1}:1 ".encode() not in output
                ):
                    raise ValueError(f"missed motion {i+1}")
            elapsed = time.perf_counter_ns() - start
            client.finish(":q\r")
    values = samples[20:]
    p95 = sorted(values)[math.ceil(0.95 * len(values)) - 1]
    return dict(
        duration_ns=elapsed,
        median_ns=statistics.median(values),
        p95_ns=p95,
        warmup_ns=samples[:20],
        samples_ns=values,
        passed=0 < p95 < 16_000_000 and elapsed >= 5e9,
    )


if __name__ == "__main__":
    import hashlib

    folder = ROOT / ".work/phase8"
    receipt = json.loads((folder / "verified.json").read_bytes())
    program = folder / "release/red-k1"
    sha = hashlib.sha256(program.read_bytes()).hexdigest()
    if sha != receipt["builds"]["release"]["editor"]["sha256"]:
        raise ValueError("unverified app")
    result = measure(program)
    result["sha256"] = sha
    (folder / "motion.json").write_text(json.dumps(result, indent=2) + "\n")
    print("motion p95", result["p95_ns"], "ns")
    if not result["passed"]:
        raise SystemExit("timing gate failed")
