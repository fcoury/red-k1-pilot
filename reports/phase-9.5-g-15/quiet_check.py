"""Record CPU load around an unchanged G.15 latency run on macOS."""

from pathlib import Path
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g15"


def sample(n):
    proc = subprocess.Popen(
        ["iostat", "-w", "1", "-c", str(n + 1)], text=True, stdout=subprocess.PIPE
    )
    return proc


def finish(proc):
    out, _ = proc.communicate(timeout=20)
    if proc.returncode:
        raise RuntimeError("iostat failed")
    values = []
    for line in out.splitlines():
        fields = line.split()
        if len(fields) == 9 and fields[5].isdigit():
            values.append(int(fields[5]))
    # The first row covers the time since boot.
    return values[1:]


if __name__ == "__main__":
    samples = []
    until = time.monotonic() + 120
    while time.monotonic() < until:
        readings = finish(sample(2))
        if len(readings) != 2:
            raise RuntimeError("missing interval CPU data")
        samples.extend(readings)
        print("idle percent", readings, flush=True)
        if min(readings) >= 10:
            break
    quiet = min(readings) >= 10
    concurrent = sample(12)
    result = subprocess.run([sys.executable, "-B", str(ROOT / "phase95g15/latency.py")], cwd=ROOT)
    during = finish(concurrent)
    data = dict(
        before_idle_percent=samples,
        quiet_before=quiet,
        during_idle_percent=during,
        passed=result.returncode == 0,
    )
    (WORK / "cpu.json").write_text(json.dumps(data, indent=2) + "\n")
    print("idle percent during", during)
    raise SystemExit(result.returncode)
