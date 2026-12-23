"""Record Save As behavior separately from the unchanged path comparisons."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panes import WORK, host, verify, fixed, require
from reference_panes import (
    opened,
    PROFILES,
    red,
    command,
    perform,
    wait,
    rows,
    focus,
    record,
    compare,
)
from cases_panes import case, body

SAVES = [
    f"{axis}-{owner}-{policy}"
    for axis in ("split", "vsplit")
    for owner in ("shared", "first", "second")
    for policy in ("default", "file")
]


def save(exe, vm, name):
    axis, owner, policy = name.split("-")
    c = case(
        name, axis, same=owner == "shared", options="show_symbols=false" if policy == "file" else ""
    )
    with opened(exe, c, vm) as (root, run):
        perform(run, c["steps"][0])

        def labels(s):
            return [p.strip() for p in s[0].split("│")] if axis == "vsplit" else [s[0], s[11]]

        left = "lib   a.rs"
        right = left if owner == "shared" else "docs   b.md"
        wait(run, lambda s: labels(s) == [left, right])
        if owner == "first":
            focus(run)
            wait(run, lambda s: "[1/2]" in s[-2])
        command(run, "w new.rs")
        wait(run, lambda s: "new.rs" in s[-2])
        now = " new.rs"
        if vm or policy == "file":
            if owner != "second":
                left = now
            if owner != "first":
                right = now
        time.sleep(0.23)
        wait(run, lambda s: labels(s) == [left, right])
        require(
            (root / "new.rs").read_text() == body("B" if owner == "second" else "A"),
            "unexpected saved bytes",
        )
    return name


def visits():
    for axis in ("split", "vsplit"):
        for key, steps in [
            ("hidden-b", ["j", ":bp", "focus", ":bn"]),
            ("hidden-a", ["focus", "j", ":bn", "focus", ":bp"]),
            ("visible-a", ["focus", "j", "focus", ":bp"]),
            ("return", ["G", "focus", "29j", ":bn", "focus", ":bp"]),
            ("shared", ["focus", "15j", ":bn", ":bp", "focus", ":bn"]),
        ]:
            yield case(axis + "-" + key, axis, steps)
    for height in (10, 13, 16, 17, 18, 19):
        for slot in (0, 1):
            switch = ["focus"] if slot == 0 else []
            resize = f"resize:72:{height}"
            yield case(f"move-{height}-{slot}", "split", [resize, *switch, "15j", "j"])
            yield case(
                f"focus-{height}-{slot}",
                "split",
                [*switch, "15j", "focus", resize, "focus", "focus", "focus", "j"],
                same=slot == 1,
            )


def execute(exe, worker):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda c: record(exe, c, worker), visits()))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    checks = {}
    first = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        outcomes = execute(exe, vm)
        if first is None:
            first = outcomes
        compare(first, outcomes)
        with ThreadPoolExecutor(max_workers=3) as pool:
            checks[mode] = list(pool.map(lambda n: save(exe, vm, n), SAVES))
        checks[mode].extend(o["name"] for o in outcomes)
        print(mode, len(checks[mode]), "review outcomes passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(checks, indent=2) + "\n")
