"""Measure repaint latency with the previous workload and the unchanged session hook."""

from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g4"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def roundtrip():
    import time, statistics

    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "session_restore.lua").write_bytes(
            (ROOT / "reference/plugins/session_restore.lua").read_bytes()
        )
        (root / "saved.txt").write_text("".join(f"line {i}\n" for i in range(250)))
        save = root / "store.json"
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--plugin",
            "session_restore.lua",
            "--plugin-state",
            save.name,
        ]
        with terminal(
            exe, root, [*args, "--grant-session-save", "session_restore", "saved.txt"]
        ) as (client, initial):
            if b"Loaded session_restore" not in initial:
                client.through(b"Loaded session_restore")
                client.through(END)
            samples = []
            start = time.perf_counter_ns()
            for i in range(120):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                out = client.key(b"j")
                samples.append(time.perf_counter_ns() - before)
                if f" {i+2}:1 ".encode() not in out:
                    raise ValueError(f"missed movement {i}")
            before = time.perf_counter_ns()
            client.finish(":q\r")
        exit_ns = time.perf_counter_ns() - before
        contents = save.read_bytes()
        with terminal(exe, root, [*args, "--grant-restore", "session_restore"]) as (
            client,
            initial,
        ):
            if b" 121:1 " not in initial:
                client.through(b" 121:1 ")
                client.through(END)
            client.finish(":q\r")
        if save.read_bytes() != contents:
            raise RuntimeError("restore changed state")
    values = samples[20:]
    return dict(
        warmups=20,
        exit_ns=exit_ns,
        samples_ns=values,
        median_ns=statistics.median(values),
        p95_ns=sorted(values)[94],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["roundtrip"] = roundtrip()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("Editor p95", stats["p95_ns"], "ns. Session p95", stats["roundtrip"]["p95_ns"], "ns")
    if not stats["passed"] or not 0 < stats["roundtrip"]["p95_ns"] < 16_000_000:
        raise SystemExit("latency threshold failed")
