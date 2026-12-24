"""Inspect requests sent to the real worker across wheel scrolling, activation and close."""

from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_wheel import WORK, fixed, host, verify, require
from reference_wheel import (
    case,
    opened,
    reveal,
    press,
    wheel,
    pair,
    key,
    TITLE,
    TARGET,
    rows,
    wait,
    observe,
)
from live_activate import relay, requests, source, success, close


def trace(root):
    return [msg for _, msg in map(json.loads, (root / ".trace").read_text().splitlines())]


def wire(exe, vm, name):
    c = case(name, count=500 if name == "dense" else 44, lines=500 if name == "dense" else 3)
    c["navigate"] = name != "search-only"
    if name == "replace":
        c["after"] = ["C-q"]
    allowed = name not in ("search-only", "picker-only")

    def setup(root, script, args):
        relay(root, args, vm, "trace")

    with opened(exe, c, vm, allow=allowed, modify=setup) as (root, run):
        reveal(run, c)
        before = trace(root)
        grant = next(x for x in before if x.get("op") == "load")
        require(
            grant.get("project_panel") and bool(grant.get("project_panel_open")) == allowed,
            "incorrect grant",
        )
        exports = [
            e
            for msg in before
            if (e := msg.get("response", {}).get("value")) and e.get("kind") == "panel"
        ]
        last = exports[-1]
        require(last["turn"] == (2 if name == "replace" else 1), "wrong export")
        press(run, 120, wheel(repeat=2))
        time.sleep(0.17)
        view = observe(root, run, 120, False)
        first = 480 if name == "dense" else 7
        require(view["selected"] == 4 and f":{first}:" in view["rows"][0], "wrong wheel result")
        require(before == trace(root), "wheel sent a worker request")
        source(run)
        row = 4 if name == "keyboard" else 21 if name == "dense" else 2
        if name == "keyboard":
            key(run, "Enter")
        else:
            press(run, 120, pair(row, 1, 64))
        if allowed:
            index = first + row - 1
            column = 5 if name == "dense" else 4
            success(run, f"{index}:{column+1}")
            calls = requests(root)
            require(len(calls) == 1, "wrong number of requests")
            msg = calls[0]
            require(
                set(msg) - {"id", "theme"} == {"op", "handle", "turn", "index", "row_id"}
                and msg["index"] == index
                and msg["row_id"] == f"{root/TARGET}:{index-1}:{column}"
                and all(last[k] == msg[k] for k in ("handle", "turn")),
                "mismatched target",
            )
        else:
            time.sleep(0.16)
            require(
                observe(root, run, 120, False)["selected"] == row and before == trace(root),
                "read-only panel sent action",
            )
            source(run)
        close(run)
        wait(run, lambda s: len(requests(root, "project_panel_close")) == 1)
        after = trace(root)[len(before) :]
        require(
            [x["op"] for x in after]
            == (["project_panel_activate"] if allowed else []) + ["project_panel_close"],
            "unexpected effect",
        )
        require(all(last[k] == after[-1][k] for k in ("handle", "turn")), "wrong close identity")
        require(not (root / ".state").exists(), "unexpected storage")
    return name


CASES = ["authorized", "keyboard", "search-only", "picker-only", "replace", "dense"]

if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    result = {}
    for mode in host.MODES:
        result[mode] = [wire(host.program(mode), host.worker(mode), name) for name in CASES]
        print(mode, len(result[mode]), "wheel protocol checks passed", flush=True)
    verify(info)
    (WORK / "channel.json").write_text(json.dumps(result, indent=2) + "\n")
