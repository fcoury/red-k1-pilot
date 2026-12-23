"""Observe the status row during two rapid tmux resizes, then verify the click."""

from pathlib import Path
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g14"))
from live_jump import WORK, ONE, opened, paint, wait, rows, jump, host, verify, require


def check(exe, vm):
    with opened(exe, ONE, vm) as (root, run):
        paint(root, run)
        run("resize-window", "-t", "pilot", "-x", "51", "-y", "24")
        run("resize-window", "-t", "pilot", "-x", "79", "-y", "24")
        wait(run, lambda s: s[0].endswith(" draw"))
        time.sleep(0.18)
        sample = rows(run)
        late = not sample[-2].endswith(" 4:13")
        # The first row is identical at all three widths. Require the
        # complete status line at the final width before reading position.
        settled = wait(run, lambda s: len(s[-2]) == 78 and s[0].endswith(" draw"))
        require(
            settled[-2].endswith(" 4:13") and settled[0].endswith(" draw"),
            "lost position after resize",
        )
        jump(run)
        return "delayed" if late else "ready"


if __name__ == "__main__":
    data = json.loads((WORK / "verified.json").read_bytes())
    verify(data)
    for i in range(15):
        print(i, check(host.program("asan"), host.worker("asan")), flush=True)
    for mode in ("release", "asan"):
        subprocess.run(
            [
                sys.executable,
                "-B",
                Path(__file__).with_name("frame.py"),
                host.program(mode),
                host.worker(mode),
            ],
            check=True,
        )
    verify(data)
