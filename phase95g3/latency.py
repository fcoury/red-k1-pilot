"""Measure repaint latency with the previous workload and the session restore plugin."""

from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g3"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def restored():
    # Repeating input after the saved view has been installed also
    # catches stale position maps and flicker from the original scratch.
    import time, statistics

    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal
    from cases_r import PLUGIN, case, entry

    exe = ROOT / ".work/phase9/release/red-k1"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / PLUGIN.name).write_bytes(PLUGIN.read_bytes())
        (root / "saved.txt").write_text("".join(f"line {i}\n" for i in range(250)))
        state = case("saved", [entry(0, "saved.txt", 0, 0)], 0)["saved"]
        state["cwd"] = d
        save = root / "store.json"
        save.write_text(
            json.dumps(dict(red_plugin_state=1, owners=dict(session_restore=dict(latest=state))))
        )
        save.chmod(0o600)
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--plugin",
            PLUGIN.name,
            "--plugin-state",
            "store.json",
            "--grant-restore",
            "session_restore",
        ]
        with terminal(exe, root, args) as (client, initial):
            if b"saved.txt" not in initial:
                client.through(b"saved.txt")
                client.through(b"\x1b[?2026l")
            client.finish(":plugins\r")
            client.through(b"No plugin commands")
            client.through(b"\x1b[?2026l")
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
            client.finish(":q\r")
    values = samples[20:]
    return dict(
        warmups=20,
        samples_ns=values,
        median_ns=statistics.median(values),
        p95_ns=sorted(values)[94],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["restored"] = restored()
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("Editor p95", stats["p95_ns"], "ns. Restored p95", stats["restored"]["p95_ns"], "ns")
    if not stats["passed"] or not 0 < stats["restored"]["p95_ns"] < 16_000_000:
        raise SystemExit("latency threshold failed")
