"""Compare keyboard selection, visible annotations, busy state and delayed queries."""

import json
from pathlib import Path
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_w import case, symbol
from reference_w import (
    WORK,
    PROFILES,
    red,
    fixed,
    opened,
    command,
    COMMAND,
    request,
    respond,
    stable,
    wait,
    showing,
    send,
    keys,
)
from verify_w import host, verify, require

SPIN = re.compile("[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]")


def shortcuts(exe, vm, seq):
    c = case("keys")
    pages = "C-d" in seq
    result = [symbol(f"row{i}", 5) for i in range(19)] if pages else c["initial"]
    with opened(exe, c, vm) as (root, run):
        command(run, COMMAND)
        request(root, run, 0, "")
        respond(root, result=result)
        stable(run, c)
        seen = []
        for key, label in seq.items():
            run("send-keys", "-t", "pilot", key)
            screen = wait(
                run,
                lambda s: showing(s) and any("›" in r and label in r and ".rs:" in r for r in s),
            )
            seen.append(label)
        keys(run, ["Enter"])
        other = seen[-1] == "print_it"
        file, pos = ("other.rs", "2:4") if other else ("sample.rs", "6:4")
        wait(run, lambda s: not showing(s) and file in s[-2] and s[-2].rstrip().endswith(" " + pos))
        return dict(marked=seen, file=file, position=pos)


def widths(exe, vm):
    c = case("columns")
    name = "register_workspace_symbol_provider"
    with opened(exe, c, vm) as (root, run):
        command(run, COMMAND)
        request(root, run, 0, "")
        respond(root, result=[symbol(name, 5, container="registration")])
        screen = wait(run, lambda s: any(name in r and "registration" in r for r in s))
        row = next(r for r in screen if name in r)
        value = " ".join(row.split(name)[1].split("│")[0].split())
        require(value == "registration sample.rs:", value)
        keys(run, ["Enter"])
        wait(run, lambda s: not showing(s) and s[-2].rstrip().endswith(" 6:4"))
        return value


def timing(exe, vm):
    c = case("delay")
    with opened(exe, c, vm) as (root, run):
        command(run, COMMAND)
        request(root, run, 0, "")

        def spinner(screen):
            match = SPIN.search("".join(screen))
            return match[0] if match else ""

        icon = spinner(wait(run, lambda s: spinner(s)))
        wait(run, lambda s: spinner(s) and spinner(s) != icon)
        respond(root, result=c["initial"])
        stable(run, c)
        keys(run, ["Backspace"])
        request(root, run, 1, "")
        respond(root, 1, result=c["initial"])
        stable(run, c)
        before = time.monotonic_ns()
        send(run, "pri")
        screen = wait(
            run,
            lambda s: any("print_it" in r and "›" in r for r in s)
            and not any("alpha" in r and "sample.rs:6:4" in r for r in s),
        )
        response = request(root, run, 2, "pri")
        delay = (response["received_ns"] - before) / 1e6
        require(90 <= delay < 2500, "query delay " + str(delay))
        respond(root, 2, result=[symbol("print_it", 1, file="other.rs")])
        stable(run, c)
        require(not (root / "request-3").exists(), "unexpected queries")
        keys(run, ["Enter"])
        wait(
            run,
            lambda s: not showing(s) and "other.rs" in s[-2] and s[-2].rstrip().endswith(" 2:4"),
        )
        return dict(delay_ms=round(delay, 2), queries=["", "", "pri"], animated=True)


def check(exe, vm=None):
    return dict(
        down=shortcuts(exe, vm, {"C-j": "print_it"}),
        up=shortcuts(exe, vm, {"Down": "print_it", "C-k": "alpha"}),
        paging=shortcuts(exe, vm, {"C-d": "row7", "C-u": "row0"}),
        columns=widths(exe, vm),
        timing=timing(exe, vm),
    )


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for m, (exe, vm) in {
        **{"rust-" + m: (red(m), None) for m in PROFILES},
        **{m: (host.program(m), host.worker(m)) for m in host.MODES},
    }.items():
        results[m] = check(exe, vm)
        print(m, results[m]["timing"], flush=True)
    verify(info)
    (WORK / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
