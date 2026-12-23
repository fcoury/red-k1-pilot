"""Replay real command continuations, including pending and superseded work."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_find import host, fixed, WORK, require
from reference_find import PLUGIN, PROFILES, TITLE, PLACEHOLDER, EMPTY
from channel_z import exchange


def load():
    return dict(
        id=1,
        op="load",
        source=PLUGIN.read_text(),
        language="lua",
        owner="project_search",
        project_search=True,
    )


def value(v, call=3):
    return dict(id=2, call=call, response=dict(ok=True, value=v))


def event(kind, seq=1, handle=1, **fields):
    return value(dict(handle=handle, seq=seq, kind=kind, **fields))


def wanted(method, seq=1, **fields):
    return dict(id=2, call=3, method=method, params=dict(handle=1, seq=seq, **fields))


def check(vm):
    cmd = dict(id=2, op="command", name="ProjectSearch")
    start = [load(), cmd, value(dict(value=None), 1), value(dict(value=None), 2)]
    query = event("query", query="abc")
    timer = event("timer", timer_id="p-1-1")
    request = [*start, query, timer]
    row = dict(
        id="test:0:0",
        label="test",
        annotation=":1:1",
        detail="abc",
        data=dict(preview=dict(path="/test", line=0, column=0)),
    )
    first = event("first", request_id=1, item=row)
    hit = dict(
        items=[row],
        total=1,
        preview_enabled=True,
        error="",
        truncated=False,
        generation=0,
        root=".",
    )
    done = event("result", request_id=1, result=hit)
    clear = event("query", 2, query="")
    flow = [*request, first, done, clear, value(None)]
    actual = exchange(vm, flow)
    require(actual[0]["events"] == ["timeout:callback"], "unscoped events")
    require(
        actual[1:3]
        == [
            dict(id=2, call=i, method="GetStorage", params=dict(key=k))
            for i, k in enumerate(["history_by_cwd", "filters"], 1)
        ],
        "unexpected reads",
    )
    require(
        actual[3]
        == dict(
            id=2,
            call=3,
            method="OpenPicker",
            params=dict(
                items=[],
                title=TITLE,
                placeholder=PLACEHOLDER,
                project_search=dict(handle=1),
                query="",
                selection="",
                status=EMPTY,
            ),
        ),
        "opening",
    )
    end = dict(id=2, effects=[])
    require(
        actual[4:]
        == [
            wanted(
                "ProjectQuery",
                query="abc",
                delay_ms=100,
                timer_id="p-1-1",
                status="Searching (0/500)",
            ),
            wanted("ProjectSearch", query="abc", preview=True, regex=True, request_id=1),
            wanted("ProjectUpdate", request_id=1, count=1, status="Searching (1/500)"),
            wanted("ProjectUpdate", request_id=1, count=1, status="1 matches"),
            wanted("ProjectQuery", 2, query="", delay_ms=0, status=EMPTY),
            end,
        ],
        "search continuation",
    )
    for i in range(4, 9):
        require(exchange(vm, [*flow[:i], value(None)])[-1] == end, "cancel")
    second = event("query", 4, query="xyz")
    later = event("timer", 4, timer_id="p-1-4")
    overlap = [*request, first, second, later]
    outcome = exchange(vm, [*overlap, value(None)])
    require(
        outcome[-2]
        == wanted("ProjectSearch", 4, query="xyz", preview=True, regex=True, request_id=2)
        and outcome[-1] == end,
        "superseded request",
    )
    full = dict(hit, items=[dict(row, id=str(n)) for n in range(500)], total=500, truncated=True)
    for result, description in [
        (full, "500 matches (limit reached)"),
        (
            dict(hit, items=[], total=0, preview_enabled=False, error="Invalid regex"),
            "Invalid regex",
        ),
    ]:
        reply = exchange(vm, [*request, event("result", request_id=1, result=result), value(None)])
        require(
            reply[-2]
            == wanted(
                "ProjectUpdate", request_id=1, count=len(result["items"]), status=description
            ),
            "result status",
        )
    bad = [
        [*start, event("query", query="abc", path="../secret")],
        [*start, event("query", handle=1.0, query="abc")],
        [*start, query, event("timer", timer_id="p-1-1", query="abc")],
        [*request, event("first", request_id=1.0, item=row)],
        [*request, event("result", request_id=1, result=dict(hit, generation=99))],
        [*request, event("result", request_id=1, result=dict(hit, total=-2))],
        [*request, event("result", request_id=1, result=dict(hit, total=2))],
        [*request, event("result", request_id=1, result=dict(hit, extra=True))],
        [*start, event("query", handle=2, query="x")],
        [*start, event("query", 0, query="x")],
        [*start, query, query],
        [*start, timer],
        [*start, query, event("timer", timer_id="p-2-1")],
        [*request, timer],
        [*request, first, first],
        [*request, event("first", request_id=2, item=row)],
        [*request, event("result", request_id=7, result=hit)],
        [*request, done, first],
        [*request, done, done],
        [*request, event("select", request_id=1, index=1)],
        [*overlap, done],
        [*overlap, event("result", 4, request_id=1, result=hit)],
        [*overlap, event("first", 4, request_id=1, item=row)],
        [*request, clear, first],
        [*request, event("result", request_id=1, result=dict(hit, items=full["items"] + [row]))],
    ]
    for transcript in bad:
        replies = exchange(vm, transcript)
        require(
            len(replies) == len(transcript) and "error" in replies[-1],
            "did not reject stale or foreign event on its own turn",
        )
    return dict(
        cancelled=5, rejections=len(bad), updates=actual[4:-1], limit=500, replacement=outcome[-2]
    )


if __name__ == "__main__":
    fixed()
    results = {m: check(host.worker(m)) for m in PROFILES}
    require(results["debug"] == results["release"], "profile drift")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        "Both workers passed",
        results["debug"]["rejections"],
        "rejections, cancellation, first match and completion",
    )
