"""Recheck G.7 unchanged except for its now supported 65-entry journey."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_z import host, WORK, require
import live_y
import live_z


def run(mode, name):
    exe, worker = host.program(mode), host.worker(mode)
    if name == "too-many":
        live_z.check(exe, worker, "limit")
        return "65-now-supported"
    return live_y.check(exe, worker, name)


if __name__ == "__main__":
    live_y.fixed()
    info = json.loads((live_y.WORK / "public.json").read_bytes())
    live_y.verify(info)
    require(
        len(live_y.ALL) == 37 and live_y.ALL.count("too-many") == 1, "changed previous inventory"
    )
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(pool.map(lambda n: run(mode, n), live_y.ALL))
        print(mode, "36 prior checks and 65-symbol replacement passed", flush=True)
    live_y.verify(info)
    (WORK / "prior-g7-live.json").write_text(json.dumps(results, indent=2) + "\n")
