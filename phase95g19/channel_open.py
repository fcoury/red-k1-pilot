"""Challenge the worker with real and invalid project picker selections."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_open import WORK, host, fixed, require
from reference_open import PROFILES
from channel_find import load, value, event
from channel_z import exchange


def row(i):
    path = "/project/lib/blue.txt"
    location = dict(path=path, line=i, column=3, column_encoding="utf8-byte")
    return dict(
        id=f"{path}:{i}:3",
        label="blue.txt",
        annotation=f"lib/:{i+1}:4",
        detail="   abc",
        data=dict(location=location, preview=dict(path=path, line=i, column=3)),
    )


def check(vm):
    cmd = dict(id=2, op="command", name="ProjectSearch")
    startup = dict(load(), project_open=True, project_root="/project")
    begin = [startup, cmd, value(dict(value=None), 1), value(dict(value=None), 2)]
    query = event("query", query="abc")
    timer = event("timer", timer_id="p-1-1")
    first = event("first", request_id=1, item=row(1))
    hit = dict(
        items=[row(1), row(3)],
        total=2,
        preview_enabled=True,
        error="",
        truncated=False,
        generation=0,
        root="/project",
    )
    complete = event("result", request_id=1, result=hit)
    flow = [*begin, query, timer, first, complete]
    choice = dict(kind="select", handle=1, seq=1, request_id=1, index=2, row_id=row(3)["id"])
    action = dict(
        handle=1,
        seq=1,
        request_id=1,
        index=2,
        row_id=row(3)["id"],
        location=row(3)["data"]["location"],
        direction="current",
        history_query="abc",
    )
    expected = dict(id=2, effects=[], project_open=action)
    replies = exchange(vm, [*flow, value(choice)])
    require(len(replies) == len(flow) + 1 and replies[-1] == expected, f"proposal {replies[-1]}")
    require(exchange(vm, [*flow, value(None)])[-1] == dict(id=2, effects=[]), "cancellation")
    short = [flow[:n] for n in (4, 5, 6, 7)]
    short.extend([[load(), *flow[1:]], [*flow, event("query", 2, query="changed")]])
    invalid = [[*prefix, value(choice)] for prefix in short]
    for field, v in [
        ("kind", "choose"),
        ("handle", 1.0),
        ("handle", 2),
        ("seq", 2),
        ("seq", True),
        ("request_id", 2),
        ("index", 0),
        ("index", 2.0),
        ("index", 1),
        ("index", 3),
        ("row_id", row(1)["id"]),
        ("path", "/other"),
        ("direction", "vertical"),
    ]:
        invalid.append([*flow, value(dict(choice, **{field: v}))])
    for before, after in [
        ('item, "current"', 'item, "vertical"'),
        ("    M.remember_query()\n", ""),
        (
            "    M.close_search_picker()\n    red.editor.open_location",
            "    red.editor.open_location",
        ),
        (
            'red.editor.open_location(util.get(item, "data", "location"), target)',
            'red.editor.open_location({path="/other",line=0,column=1,column_encoding="utf8-byte"},target)',
        ),
        ("    M.remember_query()\n", "    M.remember_query()\n    red.ui.message('bad')\n"),
    ]:
        source = startup["source"]
        require(before in source, "mutation drift")
        invalid.append(
            [dict(startup, source=source.replace(before, after)), *flow[1:], value(choice)]
        )
    target = 'red.editor.open_location(util.get(item, "data", "location"), target)'
    for field in ("column", "line"):
        for change in (f"loc.{field} + 0.0", f"tostring(loc.{field})"):
            replacement = (
                f'local loc = util.get(item, "data", "location")\n'
                f"    loc.{field} = {change}\n"
                "    red.editor.open_location(loc, target)"
            )
            invalid.append(
                [
                    dict(startup, source=startup["source"].replace(target, replacement)),
                    *flow[1:],
                    value(choice),
                ]
            )
    for i, messages in enumerate(invalid):
        replies = exchange(vm, messages)
        require(
            len(replies) == len(messages)
            and replies[-1]
            in (
                dict(id=2, error="Plugin command failed", effects=[]),
                dict(id=2, error="Plugin command failed"),
            ),
            f"selection {i} was not rejected on its own turn: {replies[-1]}",
        )
    return dict(proposal=expected, rejections=len(invalid), cancelled=True)


if __name__ == "__main__":
    fixed()
    results = {m: check(host.worker(m)) for m in PROFILES}
    require(results["debug"] == results["release"], "worker profiles differ")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
    print(
        "Both workers passed selection, dismissal and", results["debug"]["rejections"], "rejections"
    )
