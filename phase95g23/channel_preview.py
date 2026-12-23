"""Drive the shipped guest under a suspended project command. Check every acknowledgment."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_preview import WORK, host, require, fixed
from reference_preview import PROFILES
from channel_find import load, value, event, wanted
from channel_split import BINDINGS, row
from channel_literal import toggle, BINDING as REGEX
from channel_z import exchange

BINDING = dict(action="toggle_preview", key="Alt-p / F4", label="Toggle preview")


def item(i, shown=True):
    r = row(i)
    r["preview"] = r["data"]["preview"] if shown else None
    return r


def result(shown, n=2):
    return dict(
        items=[item(i, shown) for i in range(1, n + 1)],
        total=n,
        generation=0,
        root="/project",
        preview_enabled=shown,
        error="",
        truncated=False,
    )


def preview(turn, visible, index=0, seq=1, request_id=1):
    return event("preview", seq, request_id=request_id, turn=turn, index=index, visible=visible)


def confirm(turn, visible, index, count, status, seq=1, request_id=1):
    return wanted(
        "ProjectPreview",
        seq,
        request_id=request_id,
        turn=turn,
        index=index,
        visible=visible,
        count=count,
        status=status,
    )


def check(vm):
    base = load()
    source = dict(base, project_preview=True)
    all_grants = dict(
        source, project_toggle=True, project_open=True, project_root="/project", project_split=True
    )
    command = dict(id=2, op="command", name="ProjectSearch")
    pre = [command, value(dict(value=None), 1), value(dict(value=None), 2)]
    begin = [source, *pre]
    empty = preview(1, False, seq=0, request_id=0)
    query = event("query", query="abc")
    timer = event("timer", timer_id="p-1-1")
    first = event("first", request_id=1, item=item(1))
    done = event("result", request_id=1, result=result(True))
    initial = [*begin, query, timer, first]
    flow = [*initial, done]
    hide = preview(1, False, 2)
    show = preview(2, True, 1)
    normal = exchange(vm, [*flow, hide, show, value(None)])
    require(normal[3]["params"]["project_search"] == dict(handle=1, preview=BINDING), "binding")
    require(
        normal[-3:]
        == [
            confirm(1, False, 2, 2, "2 matches"),
            confirm(2, True, 1, 2, "2 matches"),
            dict(id=2, effects=[]),
        ],
        str(normal[-3:]),
    )
    early = exchange(vm, [*initial, preview(1, False, 1), done, show, value(None)])
    require(
        early[-4] == confirm(1, False, 1, 1, "Searching (1/500)")
        and early[-2] == confirm(2, True, 1, 2, "2 matches"),
        "first result lost",
    )
    start_hidden = [all_grants, *pre, empty, query, timer]
    late = exchange(
        vm,
        [
            *start_hidden,
            preview(2, True),
            event("first", request_id=1, item=item(1, False)),
            event("result", request_id=1, result=result(False)),
            preview(3, False, 1),
            toggle(2, "abc", False),
            value(None),
        ],
    )
    require(
        late[3]["params"]["actions"] == BINDINGS
        and late[3]["params"]["project_search"]
        == dict(handle=1, preview=BINDING, regex=True, toggle=REGEX),
        "mixed bindings",
    )
    require(
        late[4] == confirm(1, False, 0, 0, "Type to search", seq=0, request_id=0), "empty action"
    )
    require(
        late[6] == wanted("ProjectSearch", request_id=1, regex=True, query="abc", preview=False),
        "request binding",
    )
    require(
        late[7] == confirm(2, True, 0, 0, "Searching (0/500)")
        and late[-2]
        == wanted(
            "ProjectToggle",
            2,
            request_id=2,
            query="abc",
            regex=False,
            preview=False,
            status="Searching (0/500)",
        ),
        "scan or mode changed",
    )
    delayed = exchange(vm, [*begin, query, preview(1, False, request_id=0), timer, value(None)])
    require(delayed[-2]["params"]["preview"] is False, "timer lost")
    for direction in ("current", "horizontal", "vertical"):
        chosen = dict(kind="select", seq=1, handle=1, request_id=1, index=2, row_id=item(2)["id"])
        if direction != "current":
            chosen["action"] = "open_" + direction
        end = exchange(vm, [all_grants, *flow[1:], hide, value(chosen)])[-1]
        require(
            end.get("project_open")
            == dict(
                handle=1,
                seq=1,
                request_id=1,
                index=2,
                row_id=item(2)["id"],
                direction=direction,
                location=item(2)["data"]["location"],
                history_query="abc",
            ),
            "lost location",
        )
    bad = [
        [base, *pre, empty],
        [dict(base, config=dict(project_preview=True)), *pre, empty],
        [*flow, hide, hide],
        [*flow, hide, preview(2, False, 1)],
        [*begin, preview(1, False, 1, 0, 0)],
        [*start_hidden, done],
        [*flow, event("query", 2, query="new"), hide],
        [*initial, hide],
    ]
    for field, v in [
        ("turn", 0),
        ("turn", 2),
        ("turn", 1.0),
        ("seq", 0),
        ("seq", 1.0),
        ("handle", 2),
        ("request_id", 2),
        ("request_id", 1.0),
        ("index", 0),
        ("index", 1.0),
        ("index", 3),
        ("visible", True),
        ("visible", 0),
        ("visible", None),
        ("action", "export"),
        ("item", item(2)),
        ("query", "xxx"),
        ("path", "/other"),
    ]:
        event_bad = preview(1, False, 2)
        event_bad["response"]["value"][field] = v
        bad.append([*flow, event_bad])
    for old, new in [
        ('key = "Alt-p / F4"', 'key = "Alt-x"'),
        ('action = "toggle_preview"', 'action = "export"'),
        ('label = "Toggle preview"', 'label = "Other"'),
        ('label = "Toggle preview"', 'label = "Toggle preview", extra = 1'),
        ('key = "Ctrl-q"', 'key = "F4"'),
        ('key = "Ctrl-q"', 'key = "Alt-p"'),
        ("action = M.picker_action,", ""),
    ]:
        src = source["source"]
        require(old in src, old)
        bad.append([dict(source, source=src.replace(old, new)), *pre])
    for old, new in [
        ("red.state.preview = not red.state.preview", "red.state.preview = true"),
        ("red.state.items = rebuilt", "red.state.items = {}"),
        ("red.state.items = rebuilt", "red.state.items = {rebuilt[2],rebuilt[1]}"),
        ("red.state.items = rebuilt", "red.state.items = rebuilt; rebuilt[10] = rebuilt[1]"),
        ("red.state.items = rebuilt", "red.state.items = rebuilt; rebuilt.extra = true"),
        ("red.state.items = rebuilt", 'red.storage.set("filters", {})'),
        ("red.state.items = rebuilt", 'red.state.error="injected"'),
        (
            "red.ui.update_picker_badges(handle, M.badges())",
            "if red.state.preview then red.ui.update_picker_badges(handle, M.badges()) end",
        ),
    ]:
        src = source["source"]
        require(old in src, old)
        bad.append([dict(source, source=src.replace(old, new)), *flow[1:], hide])
    # The length operator can still return four with the first element missing.
    for rows in ("{nil,{},{},{}}", "{{},{},{},{}}"):
        altered = source["source"].replace("red.state.items = rebuilt", "red.state.items = " + rows)
        four = event("result", request_id=1, result=result(True, 4))
        bad.append([dict(source, source=altered), *initial[1:], four, hide])
    # A pre-G.23 plugin can attach metadata at index zero. Its selection
    # must still come from the private host snapshot, never that alias.
    alias = source["source"].replace(
        "red.state.items = result.items",
        "result.items[0] = result.items[2]; red.state.items = result.items",
    )
    legacy = dict(base, source=alias, project_open=True, project_root="/project")
    choose = dict(kind="select", handle=1, seq=1, request_id=1, index=2, row_id=item(2)["id"])
    accepted = exchange(vm, [legacy, *flow[1:], value(choose)])[-1]
    require(
        accepted.get("project_open", {}).get("location") == item(2)["data"]["location"],
        "legacy item metadata blocked selection",
    )
    bad.append([legacy, *flow[1:], value(dict(choose, index=0))])
    bad.append([dict(source, source=alias), *flow[1:]])
    for i, transcript in enumerate(bad):
        messages = exchange(vm, transcript)
        require(
            len(messages) == len(transcript)
            and messages[-1].get("error") == "Plugin command failed"
            and not messages[-1].get("effects")
            and "project_open" not in messages[-1],
            f"bad preview {i} {messages[-1]}",
        )
    return dict(
        invalid=len(bad), first=True, empty=True, restored=True, timer=True, mode=True, selections=3
    )


if __name__ == "__main__":
    fixed()
    data = {m: check(host.worker(m)) for m in PROFILES}
    require(data["debug"] == data["release"], "worker profiles differ")
    (WORK / "channel.json").write_text(json.dumps(data, indent=2) + "\n")
    print("Both profiles", data["release"])
