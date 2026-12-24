"""Validate the actual Lua filter actions, permission boundaries and stale turns."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_ignored import WORK, host, require, fixed
from reference_ignored import PROFILES, filters
from channel_literal import load, value, event, wanted, row, exchange, toggle, BINDING

IGNORE = dict(action="toggle_ignored", key="Alt-i", label="Toggle ignored")
RESET = dict(action="reset_filters", key="F6", label="Reset filters")


def change(seq, q, ignored, regex=True, action="toggle_ignored"):
    return event("filter", seq, action=action, query=q, regex=regex, hidden=False, ignored=ignored)


def reply(seq, q, ignored, number, regex=True, action="toggle_ignored"):
    return wanted(
        "ProjectToggle",
        seq,
        query=q,
        hidden=False,
        ignored=ignored,
        regex=regex,
        action=action,
        request_id=number,
        preview=True,
        status="Searching (0/500)" if q else "Type to search",
    )


def check(vm):
    base = load()
    grant = dict(base, project_ignored=True)
    both = dict(grant, project_toggle=True)
    command = dict(id=2, op="command", name="ProjectSearch")
    pre = [command, value(dict(value=None), 1), value(dict(value=None), 2)]
    start = [grant, *pre]
    show = change(1, "", True)
    msg = change(1, "abc", True)
    query = event("query", 2, query="abc")
    timer = event("timer", 2, timer_id="p-1-2")
    first = event("first", 2, request_id=1, item=row(1))
    hit = dict(
        items=[row(1)],
        total=1,
        generation=0,
        root="/project",
        preview_enabled=True,
        error="",
        truncated=False,
    )
    done = event("result", 2, request_id=1, result=hit)
    flow = [
        *start,
        show,
        query,
        timer,
        first,
        done,
        change(3, "abc", False),
        change(4, "", False, action="reset_filters"),
        value(None),
    ]
    out = exchange(vm, flow)
    binding = dict(handle=1, ignored=False, ignore=IGNORE, reset=RESET)
    require(
        out[3]["params"]["project_search"] == binding and "actions" not in out[3]["params"],
        "visibility binding",
    )
    require(out[4] == reply(1, "", True, 0), "empty toggle")
    require(
        out[6]
        == wanted(
            "ProjectSearch", 2, query="abc", regex=True, preview=True, ignored=True, request_id=1
        ),
        "timer visibility",
    )
    require(
        out[-3:]
        == [
            reply(3, "abc", False, 2),
            reply(4, "", False, 0, action="reset_filters"),
            dict(id=2, effects=[]),
        ],
        "hide/reset",
    )
    restored = [both, command, pre[1], value(dict(value=filters(False, False, True)), 2)]
    out = exchange(
        vm,
        [
            *restored,
            change(1, "abc", False, False),
            change(2, "abc", True, False),
            change(3, "abc", False, True, "reset_filters"),
            change(4, "abc", False, False, "toggle_regex"),
            value(None),
        ],
    )
    require(
        out[3]["params"]["project_search"]
        == dict(binding, ignored=True, toggle=BINDING, regex=False),
        "restored flags",
    )
    require(
        out[4:]
        == [
            reply(1, "abc", False, 1, False),
            reply(2, "abc", True, 2, False),
            reply(3, "abc", False, 3, True, "reset_filters"),
            reply(4, "abc", False, 4, False, "toggle_regex"),
            dict(id=2, effects=[]),
        ],
        "mixed filters",
    )
    pick = [
        dict(both, project_open=True, project_split=True, project_root="/project"),
        *pre,
        show,
        query,
        timer,
        first,
        done,
    ]
    selection = dict(kind="select", handle=1, seq=2, request_id=1, index=1, row_id=row(1)["id"])
    for direction in ("current", "horizontal", "vertical"):
        sel = selection if direction == "current" else dict(selection, action="open_" + direction)
        opened = exchange(vm, [*pick, value(sel)])[-1]
        require(
            opened["project_open"]["direction"] == direction
            and opened["project_open"]["location"] == row(1)["data"]["location"],
            "selected row",
        )
    mixed = dict(both, project_hidden=True)

    def dual(seq, action, h, i, r=True):
        item = change(seq, "abc", i, r, action)
        item["response"]["value"]["hidden"] = h
        return item

    mix = [
        dual(1, "toggle_hidden", True, False),
        dual(2, "toggle_ignored", True, True),
        dual(3, "toggle_regex", True, True, False),
        dual(4, "reset_filters", False, False),
    ]
    actual = exchange(vm, [mixed, *pre, *mix, value(None)])
    for n, e in enumerate(mix, 1):
        attrs = e["response"]["value"]
        answer = reply(n, "abc", attrs["ignored"], n, attrs["regex"], attrs["action"])
        answer["params"]["hidden"] = attrs["hidden"]
        require(actual[3 + n] == answer, "bad combined filter")
    invalid = [
        [dict(base, project_hidden=True), *pre, show],
        [*start, dual(1, "toggle_hidden", True, False)],
        [mixed, *pre, *mix[:2], dual(3, "reset_filters", True, False)],
        [mixed, *pre, *mix[:2], dual(3, "reset_filters", False, True)],
        [base, *pre, show],
        [dict(base, config=dict(project_ignored=True)), *pre, show],
        [*start, show, show],
        [*start, change(1, "abc", False, False, "toggle_regex")],
        [both, *pre, toggle(1, "abc", False)],
        [*start, show, query, timer, first, change(3, "abc", False), done],
        [*pick, change(3, "abc", False), value(selection)],
    ]
    for key, bad in [
        ("seq", 1.0),
        ("seq", 0),
        ("handle", 2),
        ("handle", 1.0),
        ("query", 1),
        ("action", "toggle_hidden"),
        ("action", "toggle_follow"),
        ("action", "toggle_all"),
        ("action", "reset_filters"),
        ("action", "toggle_regex"),
        ("ignored", False),
        ("ignored", "true"),
        ("ignored", 1),
        ("ignored", None),
        ("regex", False),
        ("regex", 1),
        ("hidden", True),
        ("follow", False),
        ("request_id", 1),
        ("item", row(1)),
        ("kind", "toggle_ignored"),
    ]:
        bad_event = change(1, "abc", True)
        bad_event["response"]["value"][key] = bad
        invalid.append([*start, bad_event])
    for key in ("query", "action", "regex", "hidden", "ignored"):
        bad_event = change(1, "abc", True)
        del bad_event["response"]["value"][key]
        invalid.append([*start, bad_event])
    for old, new in [
        ('key = "Alt-i"', 'key = "Alt-h"'),
        ('key = "F6"', 'key = "F8"'),
        ('key = "Alt-h"', 'key = "ALT-I"'),
        ('key = "Alt-h"', 'key = "Alt-h / F6"'),
        ('label = "Toggle ignored"', 'label = "Wrong"'),
        ('label = "Reset filters"', 'label = "Reset filters", extra=true'),
        ('action = "reset_filters"', 'action = "another"'),
        ('action = "toggle_ignored"', 'action = "toggle_hidden"'),
        ("action = M.picker_action,", ""),
    ]:
        assert old in grant["source"]
        invalid.append([dict(grant, source=grant["source"].replace(old, new)), *pre])
    for old, new in [
        ('red.storage.set("filters", {', 'red.storage.set("elsewhere", {'),
        ("ignored = current.ignored,", "ignored = false,"),
        ("hidden = current.hidden,", "hidden = true,"),
        ("follow = current.follow,", "follow = true,"),
        ("regex = current.regex,", "regex = true, extra = 1,"),
        ('table.insert(badges, "+ignored")', 'table.insert(badges, "wrong")'),
        ('table.insert(badges, "+ignored")', 'badges[2] = "+ignored"'),
        ("red.state.ignored = not red.state.ignored", "red.state.ignored = false"),
        ("M.run_search(util.text(current.query))", "M.prepare_search(util.text(current.query))"),
        (
            "red.state.ignored = not red.state.ignored",
            'red.ui.message("FORGED"); red.state.ignored = true',
        ),
        ("red.state.ignored = not red.state.ignored", 'red.ui.message("FORGED"); error("abort")'),
    ]:
        assert old in grant["source"]
        invalid.append([dict(grant, source=grant["source"].replace(old, new)), *pre, msg])
    for i, transcript in enumerate(invalid):
        out = exchange(vm, transcript)
        error = dict(id=2, error="Plugin command failed")
        require(
            len(out) == len(transcript) and out[-1] in (error, dict(error, effects=[])),
            f"invalid filter {i} yielded {out[-1]}",
        )
    return dict(
        invalid=len(invalid), reset=True, first=True, restored=True, selections=3, cancelled=True
    )


if __name__ == "__main__":
    fixed()
    data = {m: check(host.worker(m)) for m in PROFILES}
    require(data["debug"] == data["release"], "worker profiles differ")
    (WORK / "channel.json").write_text(json.dumps(data, indent=2) + "\n")
    print("Both profiles", data["release"])
