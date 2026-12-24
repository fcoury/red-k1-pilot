"""Recheck G.19 with configuration files now excluded before publication."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g28"
sys.path[:0] = [str(ROOT / "phase95g19"), str(ROOT / "phase95g3")]
import review_open as old


def exclude_config(exe, vm):
    fixture = old.journey("old-config", body="wrap=false\n# orchid39\n")

    def configure(root, script, args):
        config = root / "settings.toml"
        config.symlink_to(root / old.TARGET)
        args.extend(["--config", str(config)])

    with old.opened(exe, fixture, vm, modify=configure) as (root, run):
        old.command(run, "ProjectSearch")
        old.capture(run, "")
        query = fixture["queries"][0]
        old.send(run, query)
        old.capture(run, query)
        screen = old.rows(run)
        old.require(
            old.status(screen) == "0 matches"
            and "blue.txt" not in str(screen)
            and "# orchid39" not in str(screen),
            "configuration contents escaped",
        )
        old.keys(run, ["Enter"])
        time.sleep(0.16)
        screen = old.rows(run)
        old.require(
            old.visible(screen) and old.status(screen) == "0 matches", "accepted hidden result"
        )
        old.keys(run, ["Escape"])
        s = old.wait(run, lambda s: not old.visible(s))
        old.require(
            "ink.txt" in s[-2] and "1:1" in s[-2] and not old.history(root, vm),
            "source or history changed",
        )
    return "old-config-excluded-before-display"


def check(exe, vm, name):
    if name == "old-config":
        return exclude_config(exe, vm)
    return old.check(exe, vm, name)


def previous():
    # Run against the archived G.27 release pair, never the live project.
    data = json.loads((ROOT / "reports/phase-9.5-g-27/verified.json").read_bytes())["host"]
    exe, vm = WORK / "previous-editor", WORK / "previous-worker"
    old.require(
        hashlib.sha256(exe.read_bytes()).hexdigest() == data["builds"]["release"]["sha256"],
        "previous editor drift",
    )
    old.require(
        hashlib.sha256(vm.read_bytes()).hexdigest() == data["workers"]["release"],
        "previous worker drift",
    )
    old.check(exe, vm, "old-config")
    print("G.27 displayed the alias and refused navigation", flush=True)


if __name__ == "__main__":
    old.fixed()
    info = json.loads((old.WORK / "public.json").read_bytes())
    old.verify(info)
    old.require(
        len(old.COMMON) == 15 and len(old.K1) == 12 and old.K1.count("old-config") == 1,
        "changed G.19 inventory",
    )
    if "--previous" in sys.argv:
        previous()
    results = {}
    for m in [*("rust-" + p for p in old.PROFILES), *old.host.MODES]:
        exe, vm = (
            (old.red(m[5:]), None)
            if m.startswith("rust-")
            else (old.host.program(m), old.host.worker(m))
        )
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(
                pool.map(lambda n: check(exe, vm, n), old.COMMON + (old.K1 if vm else []))
            )
        print(m, len(results[m]), "G.19 review checks passed", flush=True)
    old.verify(info)
    (WORK / "prior-g19-review.json").write_text(json.dumps(results, indent=2) + "\n")
