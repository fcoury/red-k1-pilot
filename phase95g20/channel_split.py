"""Verify split registration, callback routing and rejection on the offending turn."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_split import WORK, host, fixed, require
from reference_split import PROFILES
from channel_open import row
from channel_find import load, value, event
from channel_z import exchange

BINDINGS = [
    dict(action="open_horizontal", key="Ctrl-s", label="Open horizontal split"),
    dict(action="open_vertical", key="Ctrl-v", label="Open vertical split"),
]


def check(vm):
    current = dict(load(), project_open=True, project_root="/project")
    startup = dict(current, project_split=True)
    cmd = dict(id=2, op="command", name="ProjectSearch")
    begin = [startup, cmd, value(dict(value=None), 1), value(dict(value=None), 2)]
    initial = [
        *begin,
        event("query", query="abc"),
        event("timer", timer_id="p-1-1"),
        event("first", request_id=1, item=row(1)),
    ]
    hit = dict(
        items=[row(1), row(3)],
        total=2,
        preview_enabled=True,
        error="",
        truncated=False,
        generation=0,
        root="/project",
    )
    flow = [*initial, event("result", request_id=1, result=hit)]
    choice = dict(kind="select", handle=1, seq=1, request_id=1, index=2, row_id=row(3)["id"])
    expected = dict(
        handle=1,
        seq=1,
        request_id=1,
        index=2,
        row_id=row(3)["id"],
        location=row(3)["data"]["location"],
        history_query="abc",
    )
    accepted = []
    for direction in ("current", "horizontal", "vertical"):
        select = choice if direction == "current" else dict(choice, action="open_" + direction)
        replies = exchange(vm, [*flow, value(select)])
        require(replies[3]["params"]["actions"] == BINDINGS, "action registration")
        require(
            replies[-1] == dict(id=2, effects=[], project_open=dict(expected, direction=direction)),
            str(replies[-1]),
        )
        accepted.append(direction)
    require(exchange(vm, [*flow, value(None)])[-1] == dict(id=2, effects=[]), "cancel")
    split = dict(choice, action="open_vertical")
    # A legal project result can exceed the ordinary dialog's 512 KiB.
    dense = [dict(row(i), detail="abc" + "x" * 2200) for i in range(500)]
    large = event("result", request_id=1, result=dict(hit, items=dense, total=len(dense)))
    last = dict(split, index=len(dense), row_id=dense[-1]["id"])
    result = exchange(vm, [*initial, large, value(last)])[-1]
    require(
        result.get("project_open")
        == dict(
            expected,
            index=len(dense),
            row_id=last["row_id"],
            location=dense[-1]["data"]["location"],
            direction="vertical",
        ),
        f"large selection {result}",
    )
    # Challenge both the item given to the action and the index used to retrieve it.
    changed = (
        startup["source"]
        .replace(
            "red.state.items = result.items",
            """result.items[0] = result.items[2]
    result.items[2].label = "changed"
    result.items[2].data.location.column = 5
    red.state.items = result.items""",
        )
        .replace(
            'M.open_item(event.item, "vertical")',
            'assert(event.item.label == "blue.txt")\n        M.open_item(event.item, "vertical")',
        )
    )
    require(
        "result.items[0]" in changed and "assert(event.item.label" in changed, "missing mutation"
    )
    edited = [dict(startup, source=changed), *flow[1:]]
    for select, direction in ((split, "vertical"), (choice, "current")):
        result = exchange(vm, [*edited, value(select)])[-1]
        require(
            result == dict(id=2, effects=[], project_open=dict(expected, direction=direction)),
            "guest changed original row",
        )
    old = exchange(vm, [current, *flow[1:], value(split)])
    require("actions" not in old[3]["params"] and "error" in old[-1], "current-only split")
    invalid = [[*initial, value(split)], [*flow, event("query", 3, query="x"), value(split)]]
    invalid.append([*edited, value(dict(split, index=0))])
    for field, v in [
        ("action", "open_horizontal "),
        ("action", "current"),
        ("action", "export"),
        ("action", "toggle_regex"),
        ("action", False),
        ("action", None),
        ("action", 1),
        ("handle", 1.0),
        ("handle", 2),
        ("seq", 0),
        ("request_id", 2),
        ("index", 1.0),
        ("index", 1),
        ("index", 3),
        ("row_id", row(1)["id"]),
        ("direction", "vertical"),
        ("query", "abc"),
        ("path", "/other"),
    ]:
        invalid.append([*flow, value(dict(split, **{field: v}))])
    for replacement in ("horizontal", "current"):
        src = startup["source"].replace(
            'M.open_item(event.item, "vertical")', f'M.open_item(event.item, "{replacement}")'
        )
        invalid.append([dict(startup, source=src), *flow[1:], value(split)])
    for old, new in [
        ('key = "Ctrl-v"', 'key = "Ctrl-k"'),
        ('label = "Open horizontal split"', 'label = "Other"'),
        ('action = "open_vertical"', 'action = "bad"'),
        ('key = "Ctrl-q"', 'key = "Ctrl-v"'),
        ("action = M.picker_action,", ""),
    ]:
        src = startup["source"]
        require(old in src, "changed reference action")
        invalid.append([dict(startup, source=src.replace(old, new)), *begin[1:]])
    for n, transcript in enumerate(invalid):
        replies = exchange(vm, transcript)
        require(
            len(replies) == len(transcript)
            and replies[-1].get("id") == 2
            and replies[-1].get("error") == "Plugin command failed"
            and not replies[-1].get("effects")
            and "project_open" not in replies[-1],
            f"invalid response {n} {replies[-1]}",
        )
    return dict(accepted=accepted, cancelled=True, current_only_denied=True, invalid=len(invalid))


if __name__ == "__main__":
    fixed()
    results = {m: check(host.worker(m)) for m in PROFILES}
    require(results["debug"] == results["release"], "worker profiles differ")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
    print("Both profiles:", results["release"])
