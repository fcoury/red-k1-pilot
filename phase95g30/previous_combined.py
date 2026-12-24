"""Recheck G.29, with its pre-Ctrl-E denial retained under each single grant."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_combined import WORK, host, require
import review_ignored as previous


def check(mode, name):
    exe, vm = host.program(mode), host.worker(mode)
    if name != "ctrl-e":
        return previous.check(exe, vm, name)
    c = previous.case(name)
    for h, i in [(True, False), (False, True), (False, False)]:
        with previous.opened(exe, c, vm, visibility=h, grant=i) as (root, run):
            original = (root / ".state").read_bytes()
            previous.begin(run)
            previous.key(run, previous.DOT)
            previous.require_view(run, False, False, True, 0)
            previous.raw(run, b"\x05\x1b[101;5u")
            time.sleep(0.2)
            previous.require_view(run, False, False, True, 0)
            previous.close(run)
            previous.intact(root, run, original)
    return "ctrl-e-denied-without-both"


if __name__ == "__main__":
    previous.fixed()
    info = json.loads((previous.WORK / "public.json").read_bytes())
    previous.verify(info)
    require(
        len(previous.ALL) == 77 and previous.ALL.count("ctrl-e") == 1, "changed previous inventory"
    )
    results = {}
    for p in previous.PROFILES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results["rust-" + p] = list(
                pool.map(lambda n: previous.check(previous.red(p), None, n), previous.COMMON)
            )
        print(p, len(previous.COMMON), "Rust controls passed", flush=True)
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(pool.map(lambda n: check(mode, n), previous.ALL))
        print(mode, len(results[mode]), "G.29 checks passed", flush=True)
    previous.verify(info)
    (WORK / "prior-g29-review.json").write_text(json.dumps(results, indent=2) + "\n")
