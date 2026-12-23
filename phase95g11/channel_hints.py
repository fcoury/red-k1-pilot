"""Check real guest callbacks, scoped labels, timer cancellation and retry limits."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_hints import WORK, host, require, fixed
from reference_hints import PLUGIN, PROFILES
from cases_hints import sample, hint
from channel_z import exchange as run


def view(lines=5, light=False):
    colors = {
        "editorInlayHint.foreground": "#928F99" if light else "#5E5E6A",
        "editor.background": "#FAF8F7" if light else "#101014",
    }
    return dict(
        viewport={"buffer_index": 0, "rows": [dict(line=i) for i in range(lines)]},
        info={"theme": {"colors": colors}},
    )


def load(**settings):
    return dict(
        id=1,
        op="load",
        language="lua",
        source=PLUGIN.read_text(),
        owner="inlay_hints",
        view=view(),
        inlay=settings,
    )


def event(i, name, **data):
    return dict(id=i, op="event", name=name, payload=data, view=view())


def answer(i, call, value):
    return dict(id=i, call=call, response=dict(ok=True, value=value))


def result(i, n, items):
    data = dict(ok=True, hints=items) if items is not None else dict(ok=False, error="not ready")
    return event(i, "lsp:inlay-result", request_id=n, result=data)


READY = event(2, "editor:ready")


def check(vm):
    init = load()
    regular = [init, READY, result(3, 1, sample())]
    registered, ready, draw = run(vm, regular)
    require(
        "editor:ready" in registered["events"] and "lsp:inlay-result" not in registered["events"],
        "private event registration",
    )
    region = dict(start=dict(line=0, character=0), end=dict(line=5, character=0))
    require(
        ready == dict(id=2, effects=[], inlay_requests=[dict(request_id=1, range=region)]),
        "initial request",
    )
    items = draw["inlay_marks"]["items"]
    require([r["text"] for r in items] == [" => Count", " => u32", " => usize"], "type labels")
    require(
        all(
            r["italic"] and not r["bold"] and r["fg"] == 0x313138 and r["priority"] == 1001
            for r in items
        ),
        "dark styling",
    )
    config = [load(parameter_hints=True), READY]
    for mode in (False, True):
        out = run(vm, [load(parameter_hints=mode), READY, result(3, 2, sample())])
        require(
            [r["request_id"] for r in out[1]["inlay_requests"]] == [1, 2], "configured activation"
        )
        text = out[2]["inlay_marks"]["items"][1]["text"]
        require(text == (" <- (value) => u32" if mode else " => u32"), "parameter setting")
    replay = run(vm, config + [result(3, 1, sample()), result(4, 2, []), result(5, 2, sample())])
    require(
        "error" in replay[2] and "error" in replay[4] and replay[3]["inlay_marks"]["items"] == [],
        "stale callback",
    )
    v = view(64, True)
    fills = [
        dict(m, view=v)
        for m in [init, READY, result(3, 1, [hint(line=i % 64) for i in range(256)])]
    ]
    marks = run(vm, fills)[2]["inlay_marks"]["items"]
    require(
        len(marks) == 64
        and all(r["text"] == " => u32,u32,u32,u32" and r["fg"] == 0xCECCD0 for r in marks),
        "64 rows",
    )
    many = run(vm, [init, READY, result(3, 1, [hint(str(i), col=0) for i in range(25)])])
    require(
        many[2]["inlay_marks"]["items"][0]["text"] == " => " + ",".join(map(str, range(24))),
        "24 hints per line",
    )
    events = [
        *regular,
        event(4, "buffer:changed"),
        answer(4, 1, "t-1"),
        event(5, "viewport:changed"),
        answer(5, 1, None),
        answer(5, 2, "t-2"),
        event(6, "timeout:callback", timer_id="t-1"),
        event(7, "timeout:callback", timer_id="t-2"),
    ]
    replies = run(vm, events)
    calls = [(r["method"], r["params"]) for r in replies if "call" in r]
    delay = ("SetTimeout", dict(delay_ms=120))
    require(calls == [delay, ("CancelTimeout", dict(timer_id="t-1")), delay], "debounce order")
    require(
        replies[-2] == dict(id=6, effects=[])
        and replies[-1]["inlay_requests"][0]["request_id"] == 2,
        "cancelled timer",
    )
    attempts = [init, READY]
    for i in range(9):
        k = 3 + 2 * i
        attempts.append(result(k, i + 1, None))
        if i < 8:
            attempts.extend(
                [answer(k, 1, f"t-{i}"), event(k + 1, "timeout:callback", timer_id=f"t-{i}")]
            )
    replies = run(vm, attempts)
    require(sum(r.get("params") == dict(delay_ms=500) for r in replies) == 8, "retry ceiling")
    require(
        sum(r.get("inlay_marks", {}).get("items") == [] for r in replies) == 9,
        "failed request did not clear",
    )
    bad = [
        ('anchor = "eol"', 'anchor = "column"'),
        ("priority = 1001", "priority = 17"),
        ('"inlay-hints"', '"private"'),
        ("line = row.line,", 'line = row.line, action = "save",'),
        ("italic = true", "italic = false"),
    ]
    for old, new in bad:
        trial = dict(init, source=init["source"].replace(old, new))
        require("error" in run(vm, [trial, *regular[1:]])[-1], "unsafe layer " + old)
    return dict(
        ready=True,
        configured=2,
        rows=64,
        per_line=24,
        records=256,
        retries=8,
        invalid=len(bad),
        stale=2,
        debounce=calls,
    )


if __name__ == "__main__":
    fixed()
    checks = {}
    for m in PROFILES:
        checks[m] = check(host.worker(m))
        print(
            m,
            "guest, debounce, retries, bounds, stale and invalid callback checks passed",
            flush=True,
        )
    (WORK / "channel.json").write_text(json.dumps(checks, indent=2) + "\n")
