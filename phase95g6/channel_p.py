"""Exercise the actual fidget script with correlated service calls in both VM builds."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_p import PLUGIN, WORK, PROFILES, fixed
from verify_p import host, require
from wire import run


def load():
    return dict(
        id=1,
        op="load",
        owner="fidget",
        language="lua",
        source=PLUGIN.read_text(),
        progress=dict(width=80, height=24, light=False),
    )


def event(i, name, **payload):
    return dict(id=i, op="event", name=name, payload=payload)


def task(i, kind, group="rust", token=42, **data):
    return event(
        i, "lsp:progress", lsp_client=dict(name=group), token=token, value=dict(kind=kind, **data)
    )


def answer(i, call=1, val="tick"):
    return dict(id=i, call=call, response=dict(ok=True, value=val))


def timer(i, delay):
    return dict(id=i, call=1, method="SetTimeout", params=dict(delay_ms=delay))


def cancel(i, call, timer_id):
    return dict(id=i, call=call, method="CancelTimeout", params=dict(timer_id=timer_id))


def check(vm):
    init = load()
    no_grant = dict(init)
    del no_grant["progress"]
    for denied in (
        no_grant,
        dict(init, discovered=True),
        dict(init, view={}),
        dict(init, progress={}),
    ):
        require(run(vm, [denied])[0].get("error") == "Plugin load failed", "invalid load accepted")
    ready = event(2, "editor:ready")
    first = task(3, "begin", title="Reading")
    start = [init, ready, first, answer(3)]
    main = [
        *start,
        task(4, "report", message="Checking", percentage=15),
        task(5, "end"),
        answer(5, val="done"),
        answer(5, 2, None),
        event(6, "timeout:callback", timer_id="done"),
    ]
    reg, initial, clock, shown, report, wait, stop, done, gone = run(vm, main)
    require(
        reg["events"] == ["editor:ready", "editor:resize", "lsp:progress", "timeout:callback"]
        and "overlay" not in reg
        and initial == dict(id=2, effects=[], overlay=[]),
        "activation",
    )
    require(
        clock == timer(3, 100) and wait == timer(5, 3000) and stop == cancel(5, 2, "tick"),
        "timer order",
    )
    require(
        shown["overlay"]
        == [
            dict(text="In progress... Reading", fg=0x5E5E6A, bold=False, italic=False),
            dict(text="rust ⠋", fg=0xC8C8D0, bold=True, italic=False),
        ],
        "initial paint",
    )
    require(report["overlay"][0]["text"] == "Checking (15%) Reading", "sticky title")
    require(
        [r["text"] for r in done["overlay"]] == ["Completed Reading", "rust ✔"]
        and gone == dict(id=6, effects=[], overlay=[]),
        "expiry",
    )
    before = main[:-1]
    again = run(
        vm,
        [
            *before,
            task(6, "begin", title="New"),
            answer(6, val=None),
            answer(6, 2, "next"),
            event(7, "timeout:callback", timer_id="done"),
        ],
    )
    require(
        again[-4] == cancel(6, 1, "done")
        and again[-3] == dict(timer(6, 100), call=2)
        and again[-1]["overlay"] == again[-2]["overlay"],
        "old timer removed a reused token",
    )
    grouped = run(vm, [*start, task(4, "begin", "rust_analyzer", title="Other")])[-1]
    require(
        [r["text"] for r in grouped["overlay"]]
        == ["In progress... Other", "rust-analyzer ⠋", "--", "In progress... Reading", "rust ⠋"],
        "groups",
    )
    invalid = [
        event(i, "lsp:progress", token=42, value=v)
        for i, v in enumerate([42, False, "partial", None], 4)
    ]
    out = run(vm, [*start, *invalid, task(8, "report", message="Still active")])
    require(
        all(x == dict(id=i, effects=[]) for i, x in enumerate(out[4:8], 4))
        and out[-1]["overlay"][0]["text"] == "Still active Reading",
        "malformed values",
    )
    frame = run(vm, [*start, event(4, "timeout:callback", timer_id="tick"), answer(4, val="new")])
    require(
        frame[-2] == timer(4, 100) and frame[-1]["overlay"][-1]["text"] == "rust ⠙", "animation"
    )
    large = [
        task(10 + i, "begin", token=i, title="x" * 4096, message="y" * 4096) for i in range(15)
    ]
    filled = run(vm, [*start, *large, task(26, "report", message="Recovered")])[-1]
    drawing = filled["overlay"]
    require(
        len(drawing) == 17
        and drawing[-2]["text"] == "Recovered Reading"
        and all(len(line["text"].encode()) <= 4096 for line in drawing)
        and sum(len(line["text"].encode()) for line in drawing) <= 32768,
        "oversized composed updates stalled the overlay",
    )
    return [
        "grant",
        "discovery",
        "mixed",
        "size",
        "activation",
        "timer-order",
        "colors",
        "title",
        "expiry",
        "token-reuse",
        "groups",
        "scalar-values",
        "animation",
        "bounded-drawing",
    ]


if __name__ == "__main__":
    fixed()
    results = {}
    for mode in PROFILES:
        results[mode] = check(host.worker(mode))
        print(mode, len(results[mode]), "progress VM checks passed")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
