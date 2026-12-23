"""Challenge the real plugin and its private picker continuation with malformed turns."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_literal import WORK, host, require, fixed
from reference_literal import PROFILES, filters
from channel_find import load, value, event, wanted
from channel_split import BINDINGS, row
from channel_z import exchange

BINDING = dict(action="toggle_regex", key="Alt-r", label="Toggle regex")


def toggle(seq, q, regex):
    return event("toggle", seq, query=q, regex=regex)


def reply(seq, q, regex, number):
    return wanted(
        "ProjectToggle",
        seq,
        query=q,
        regex=regex,
        request_id=number,
        preview=True,
        status="Searching (0/500)" if q else "Type to search",
    )


def check(vm):
    base = load()
    startup = dict(base, project_toggle=True)
    both = dict(startup, project_open=True, project_root="/project", project_split=True)
    command = dict(id=2, op="command", name="ProjectSearch")
    begin = [startup, command, value(dict(value=None), 1), value(dict(value=None), 2)]
    cold = toggle(1, "", False)
    query = event("query", 2, query="foo.bar")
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
    final = event("result", 2, request_id=1, result=hit)
    flip = toggle(3, "foo.bar", True)
    flow = [
        *begin,
        cold,
        query,
        timer,
        first,
        flip,
        toggle(4, "[", False),
        toggle(5, "", True),
        value(None),
    ]
    result = exchange(vm, flow)
    require(
        result[3]["params"]["project_search"] == dict(handle=1, toggle=BINDING, regex=True)
        and "actions" not in result[3]["params"],
        "preview toggle binding",
    )
    require(result[4] == reply(1, "", False, 0), "empty flip")
    require(
        result[6]
        == wanted("ProjectSearch", 2, query="foo.bar", regex=False, preview=True, request_id=1),
        "wrong timer",
    )
    require(
        result[8:]
        == [
            reply(3, "foo.bar", True, 2),
            reply(4, "[", False, 3),
            reply(5, "", True, 0),
            dict(id=2, effects=[]),
        ],
        str(result[8:]),
    )

    pick = [both, *begin[1:], event("query", query="abc"), toggle(2, "abc", False), final]
    select = dict(kind="select", handle=1, seq=2, request_id=1, index=1, row_id=row(1)["id"])
    for direction in ("current", "vertical", "horizontal"):
        selection = select if direction == "current" else dict(select, action="open_" + direction)
        answers = exchange(vm, [*pick, value(selection)])
        require(answers[3]["params"]["actions"] == BINDINGS, "lost split actions")
        require(answers[5] == reply(2, "abc", False, 1), "debounce not replaced")
        require(
            answers[-1].get("project_open")
            == dict(
                handle=1,
                seq=2,
                request_id=1,
                index=1,
                row_id=row(1)["id"],
                direction=direction,
                location=row(1)["data"]["location"],
                history_query="abc",
            ),
            "incorrect confirmed target",
        )
    loaded = exchange(
        vm, [*begin[:3], value(dict(value=filters(False)), 2), toggle(1, "[", True), value(None)]
    )
    require(
        loaded[3]["params"]["project_search"] == dict(handle=1, toggle=BINDING, regex=False)
        and loaded[4] == reply(1, "[", True, 1),
        "restored mode",
    )
    # The old command and config-only credentials have no toggle action.
    invalid = [
        [base, *begin[1:], cold],
        [dict(base, config=dict(project_toggle=True)), *begin[1:], cold],
        [*begin, cold, cold],
        [*begin, cold, query, flip, timer],
        [*begin, cold, query, timer, flip, final],
        [*pick, flip, value(select)],
        [*pick, value(dict(select, action="toggle_regex"))],
    ]
    for field, v in [
        ("handle", 2),
        ("handle", 1.0),
        ("seq", 1.0),
        ("seq", 0),
        ("query", None),
        ("regex", 1),
        ("regex", "false"),
        ("regex", True),
        ("hidden", False),
        ("follow", True),
        ("ignored", True),
        ("request_id", 0),
        ("item", row(1)),
        ("action", "toggle_hidden"),
        ("kind", "toggle_regex"),
    ]:
        corrupt = toggle(1, "abc", False)
        corrupt["response"]["value"][field] = v
        invalid.append([*begin, corrupt])
    for old, new in [
        ('key = "Alt-r"', 'key = "Ctrl-r"'),
        ('key = "Alt-i"', 'key = "Alt-r"'),
        ('label = "Toggle regex"', 'label = "Bad"'),
        ('action = "toggle_regex"', 'action = "bad"'),
        ("action = M.picker_action,", ""),
    ]:
        require(old in startup["source"], "binding mutation missing")
        invalid.append([dict(startup, source=startup["source"].replace(old, new)), *begin[1:]])
    for old, new in [
        ('red.storage.set("filters", {', 'red.storage.set("unrelated", {'),
        ("hidden = current.hidden,", "hidden = true,"),
        ("ignored = current.ignored,", "ignored = true,"),
        ("follow = current.follow,", "follow = true,"),
        ("regex = current.regex,", "regex = true,"),
        ("regex = current.regex,", "regex = current.regex, extra = false,"),
        ("red.state.regex = not red.state.regex", "red.state.regex = true"),
        ('table.insert(badges, "literal")', 'table.insert(badges, "other")'),
        ("M.run_search(util.text(current.query))", "M.prepare_search(util.text(current.query))"),
    ]:
        require(old in startup["source"], "action mutation missing")
        src = startup["source"].replace(old, new)
        invalid.append([dict(startup, source=src), *begin[1:], toggle(1, "x", False)])
    for i, bar in enumerate(invalid):
        out = exchange(vm, bar)
        require(
            len(out) == len(bar)
            and out[-1].get("error") == "Plugin command failed"
            and "project_open" not in out[-1]
            and not out[-1].get("effects"),
            f"accepted {i} {out[-1]}",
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
