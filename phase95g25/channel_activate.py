"""Challenge the private activation channel with valid exports and malformed callbacks."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_activate import WORK, fixed, host, require
from reference_activate import PROFILES
from channel_panel import load, event, value, item, result, exchange, show, preview


def activate(i=1, request=3, turn=1):
    return dict(
        id=request, op="project_panel_activate", handle=1, turn=turn, index=i, row_id=item(i)["id"]
    )


def expected(cmd, available=True):
    index = cmd["index"]
    location = item(index)["data"]["location"] if available else None
    return dict(
        id=cmd["id"],
        effects=[],
        project_panel_open=dict(
            handle=1,
            turn=cmd["turn"],
            index=index,
            row_id=item(index)["id"],
            direction="current",
            location=location,
        ),
    )


def check(vm):
    read = dict(
        load(), project_panel=True, project_preview=True, project_open=True, project_root="/project"
    )
    grant = dict(read, project_panel_open=True)
    prefix = [
        grant,
        dict(id=2, op="command", name="ProjectSearch"),
        value(dict(value=None), 1),
        value(dict(value=None), 2),
    ]
    start = [*prefix, event("query", query="abc"), event("timer", timer_id="p-1-1")]
    flow = [*start, event("result", request_id=1, result=result(True))]
    ready = [*flow, show(), value(None)]
    close = dict(id=6, op="project_panel_close", handle=1, turn=1)
    steps = [activate(2), activate(1, 4), activate(2, 5)]
    responses = exchange(vm, [*ready, *steps, close])
    require(
        responses[-4:] == [*map(expected, steps), dict(id=6, effects=[])], "activation or close"
    )
    latest = activate(2, turn=2)
    replaced = [*flow, show(), preview(1, False, 2), show(2, 2), value(None)]
    require(exchange(vm, [*replaced, latest])[-1] == expected(latest), "replacement")
    gone = [*flow, show(), event("query", 2, query="other"), value(None)]
    require(exchange(vm, [*gone, activate()])[-1] == expected(activate(), False), "changed query")
    last = activate(500)
    dense = [
        *start,
        event("result", request_id=1, result=result(True, 500)),
        show(),
        value(None),
        last,
    ]
    require(exchange(vm, dense)[-1] == expected(last), "500th item")
    invalid = [
        [grant, activate()],
        [*ready, close, activate(request=7)],
        [*replaced, activate()],
        [*prefix, show(index=0, seq=0, request=0), value(None), activate()],
        [read, *ready[1:], activate()],
        [dict(read, config={"project_panel_open": True}), *ready[1:], activate()],
    ]
    for field, wrong in [
        ("handle", 2),
        ("handle", 1.0),
        ("turn", 0),
        ("turn", 1.0),
        ("turn", 2),
        ("index", 0),
        ("index", 2),
        ("index", -1),
        ("index", True),
        ("index", 1.0),
        ("index", 501),
        ("row_id", "fake"),
        ("row_id", item(2)["id"]),
        ("row_id", False),
        ("location", {}),
        ("direction", "current"),
        ("history_query", "abc"),
        ("query", "abc"),
        ("theme", []),
    ]:
        invalid.append([*ready, dict(activate(), **{field: wrong})])
    for key in ("index", "turn", "handle", "row_id"):
        invalid.append([*ready, {k: v for k, v in activate().items() if k != key}])
    call = 'red.editor.open_location(util.get(item, "data", "location"), "current")'
    # Mutate only the activation handler, leaving picker selection untouched.
    begin, sep, end = grant["source"].partition("function M.export_panel_event")
    require(sep and end.count(call) == 1, "listener drift")
    for bad in [
        "",
        call + "\n" + call,
        call.replace('"current"', '"horizontal"'),
        "item.data.location.line = 0.0\n" + call,
        "item.data.location.column = 9\n" + call,
        "item.data.location.column_encoding = 'utf16'\n" + call,
        "item.data.location.path = '/other'\n" + call,
        "item.data.location.extra = 3\n" + call,
        'red.storage.set("history_by_cwd", {})\n' + call,
        'red.ui.message("FORGED")\n' + call,
        call + '\nerror("abort")',
        call + '\nred.ui.close_panel("project-search-results")',
    ]:
        mutant = begin + sep + end.replace(call, bad)
        invalid.append([dict(grant, source=mutant), *ready[1:], activate(2)])
    for n, requests in enumerate(invalid):
        replies = exchange(vm, requests)
        require(
            len(requests) == len(replies)
            and replies[-1] == dict(id=requests[-1]["id"], error="Plugin command failed"),
            f"invalid activation {n}: {replies[-1]}",
        )
    return dict(invalid=len(invalid), repeated=True, replaced=True, missing_id=True, dense=500)


if __name__ == "__main__":
    fixed()
    data = {mode: check(host.worker(mode)) for mode in PROFILES}
    require(data["debug"] == data["release"], "worker profile mismatch")
    (WORK / "channel.json").write_text(json.dumps(data, indent=2) + "\n")
    print("Both profiles", data["release"])
