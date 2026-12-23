"""Compare navigation, filtering, batches, late results and progress across real editors."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_refs import (
    PROFILES,
    WORK,
    COMMAND,
    red,
    command,
    opened,
    request,
    progress,
    respond,
    showing,
    stable,
    compare,
    keys,
    wait,
)
from cases_refs import case, location, base, FILES
from verify_refs import fixed, verify, host, require, record


def more():
    other = location(1, 3, "other.rs")
    current = location(0, 7)
    yield case("start-at-end", [location(0), *base()], move="7l")
    yield case("range-start", [location(1, 4, last=6), other], move="j")
    yield case("range-inside", [location(0, 0, last=6), other], move="2j")
    yield case("multi-current", [location(0), current, other])
    yield case("two-identical", [other, other], down=1)
    yield case("cancel-after-filter", base(), query="sample", accept=False)
    yield case("dotted-filter", base(), query="other.rs")
    yield case("prefix-filter", base(), query="sam", down=1)
    yield case("later-current", base(), move="6j")
    yield case("emoji-target", [location(8, 6)])
    yield case("combining-target", [location(9, 6)])
    yield case("combining-source", [other], move="9j4l")
    yield case(
        "nested",
        [location(1, 3, "lib/tools.rs"), location(7)],
        files={"sample.rs": FILES["sample.rs"], "lib/tools.rs": FILES["other.rs"]},
    )
    yield case(
        "hide-icon", base(), settings='[plugin_config.lsp_symbols.icons.overrides]\nreference=""'
    )
    yield case("all-first-filtered", [current] * 64 + [other])
    for n in (63, 64, 65, 127, 128, 129, 257, 513, 1024):
        yield case(
            f"batch-{n}",
            [current if i % 3 == 0 else other if i % 3 == 1 else location(6) for i in range(n)],
            down=1,
        )


def interleaved(exe, vm, scenario):
    c = case(scenario, base())
    with opened(exe, c, vm) as (root, run):
        command(run, COMMAND)
        request(root, run)
        if scenario == "cancel":
            keys(run, ["Escape"])
            wait(run, lambda s: not showing(s))
            command(run, COMMAND)
            request(root, run, 1)
        else:
            progress(root, run, 0, ("updating", "begin"))
            respond(root, result=[location(0, 7)])
            wait(run, lambda s: any("Waiting for language server..." in r for r in s))
            progress(root, run, 1, ("updating", "end"))
            request(root, run, 1)
        respond(root, 1, result=base())
        view = stable(run, c)
        if scenario == "cancel":
            respond(root, result=[location(7)])
            wait(run, lambda s: (root / "sent-0").exists())
            time.sleep(0.12)
            require(view == stable(run, c), "retired reply replaced rows")
        keys(run, ["Down", "Enter"])
        wait(run, lambda s: not showing(s) and "other.rs" in s[-2] and s[-2].endswith(" 2:4"))
        return view


def exercise(exe, vm):
    with ThreadPoolExecutor(max_workers=2) as pool:
        frames = list(pool.map(lambda c: record(exe, c, vm), more()))
    mixed = {k: interleaved(exe, vm, k) for k in ("cancel", "retry")}
    return frames, mixed


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    results = {}
    mixed = {}
    expected = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        frames, mixed[mode] = exercise(exe, vm)
        if expected is None:
            expected = frames
        compare(expected, frames)
        require(mixed[mode] == mixed["rust-debug"], "stale or retry difference")
        if vm:
            results[mode] = [c["name"] for c in frames]
        print(
            mode, len(frames), "additional journeys plus cancellation and retry passed", flush=True
        )
    verify(receipt)
    for name, checks in [("regressions", results), ("stale", mixed)]:
        (WORK / (name + ".json")).write_text(json.dumps(checks, indent=2) + "\n")
