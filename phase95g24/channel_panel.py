"""Exercise the real Lua export sequence, private close callback and stale turns."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panel import WORK, fixed, host, require
from reference_panel import TITLE, PROFILES
from channel_preview import load, event, value, wanted, item, result, exchange, preview

BINDING = dict(action="export", key="Ctrl-q", label="Export results")
ID = "project-search-results"


def show(turn=1, index=1, seq=1, request=1):
    return event("panel", seq, request_id=request, turn=turn, index=index)


def shown(count=2, turn=1, index=1, seq=1, request=1):
    return wanted(
        "ProjectPanel",
        seq,
        request_id=request,
        turn=turn,
        index=index,
        count=count,
        panel_id=ID,
        side="right",
        title=TITLE,
        width=64,
        focus=True,
    )


def check(vm):
    base = load()
    grant = dict(base, project_panel=True, project_preview=True)
    before = [
        grant,
        dict(id=2, op="command", name="ProjectSearch"),
        value(dict(value=None), 1),
        value(dict(value=None), 2),
    ]
    query = event("query", query="abc")
    start = [*before, query, event("timer", timer_id="p-1-1")]
    first = [*start, event("first", request_id=1, item=item(1))]
    flow = [*first, event("result", request_id=1, result=result(True))]
    close = dict(id=3, op="project_panel_close", handle=1, turn=1)
    idle = show(index=0, seq=0, request=0)
    opened = exchange(vm, [*before, idle, value(None), close])
    require(
        opened[3]["params"]["project_search"]["panel"] == BINDING
        and "actions" not in opened[3]["params"],
        "wrong binding",
    )
    require(
        opened[4:]
        == [
            shown(count=0, index=0, seq=0, request=0),
            dict(id=2, effects=[]),
            dict(id=3, effects=[]),
        ],
        "empty panel",
    )
    repeat = [*flow, show(), preview(1, False, 2), show(2, 2), value(None)]
    responses = exchange(vm, [*repeat, dict(close, turn=2)])
    require(
        responses[-5] == shown()
        and responses[-3] == shown(2, 2, 2)
        and responses[-1] == dict(id=3, effects=[]),
        "repeat export",
    )
    invalid = [
        [base, *before[1:], idle],
        [dict(base, config={"project_panel": True}), *before[1:], idle],
        [*before, query, show(index=0, request=0)],
        [*start, show(index=0)],
        [*first, show()],
        [*flow, show(), show()],
        [*flow, event("query", 2, query="new"), show()],
    ]
    for field, val in [
        ("seq", 0),
        ("seq", 1.0),
        ("handle", 2),
        ("request_id", 0),
        ("request_id", 1.0),
        ("turn", 0),
        ("turn", 2),
        ("turn", 1.0),
        ("index", 0),
        ("index", 3),
        ("index", 2.0),
        ("query", "abc"),
        ("rows", []),
        ("id", 1),
        ("action", "export"),
        ("index", True),
    ]:
        bad = show()
        bad["response"]["value"][field] = val
        invalid.append([*flow, bad])
    for old, new in [
        ('key = "Ctrl-q"', 'key = "Ctrl-x"'),
        ('key = "Alt-i"', 'key = "Ctrl-q"'),
        ('label = "Export results"', 'label = "Bad"'),
        ('label = "Export results"', 'label = "Export results", extra=true'),
        ('action = "export"', 'action = "other"'),
        ("action = M.picker_action,", ""),
        ('red.on("panel:event:project-search-results", M.export_panel_event)', ""),
    ]:
        require(old in grant["source"], old)
        invalid.append([dict(grant, source=grant["source"].replace(old, new)), *before[1:]])
    update = 'red.ui.update_panel("project-search-results", rows)'
    lower = 'local low=string.lower\nstring.lower=function(k) if k=="CTRL-Q" then return "alt-i" else return low(k) end end\n'
    invalid.append(
        [
            dict(grant, source=lower + grant["source"].replace('key = "Alt-i"', 'key = "CTRL-Q"')),
            *before[1:],
        ]
    )
    focus = 'red.ui.focus_panel("project-search-results")'
    for old, new in [
        ('side = "right"', 'side = "left"'),
        ("width = 64", "width = 64.0"),
        ("width = 64", "width = 65"),
        ("width = 64", "width = 64, extra=true"),
        ('title = "Project Search Results"', 'title = "Other"'),
        ('kind = "file"', 'kind = "group"'),
        (focus, ""),
        (focus, focus + "\n" + focus),
        (update, ""),
        (update, update + "\n" + update),
        (update, focus + "\n" + update),
        (update, update.replace("project-search-results", "other")),
    ]:
        require(old in grant["source"], old)
        invalid.append([dict(grant, source=grant["source"].replace(old, new)), *flow[1:], show()])
    for change in [
        "rows[1]=nil",
        "rows[10]=rows[1]",
        "rows[1],rows[2]=rows[2],rows[1]",
        "rows[1.5]={}",
        "local t=math.type; math.type=function(k) return k==1.5 and 'integer' or t(k) end; rows[1.5]={}",
        "red.ui.message('UNEXPECTED EXPORT')",
        "red.ui.warn('UNEXPECTED EXPORT'); error('stop')",
        "rows[1].id='wrong'",
        "rows[1].path='/other'",
        "rows[1].extra=true",
        "rows[1].expanded=true",
        "rows[1].right_segments[1]={text='new'}",
        "rows[1].segments[2]={text='x'}",
        "rows[1].segments[1].text='wrong'",
        "rows[1].segments[1].color='red'",
        "red.storage.set('filters',{})",
    ]:
        src = grant["source"].replace(update, change + "\n    " + update)
        invalid.append([dict(grant, source=src), *flow[1:], show()])
    for i, transcript in enumerate(invalid):
        messages = exchange(vm, transcript)
        require(
            len(messages) == len(transcript)
            and messages[-1].get("error") == "Plugin command failed"
            and "project_open" not in messages[-1]
            and not messages[-1].get("effects"),
            f"accepted invalid action {i} {messages[-1]}",
        )
    closed = [*flow, show(), value(None)]
    stale = [
        [grant, close],
        [base, close],
        [*closed, close, dict(close, id=4)],
        [*repeat, close],
        [*closed, dict(close, turn=0)],
        [*closed, dict(close, handle=2)],
        [*closed, dict(close, handle=1.0)],
        [*closed, dict(close, turn=1.0)],
        [*closed, dict(close, rows=[])],
    ]
    dismiss = 'red.ui.close_panel("project-search-results")'
    for replacement in (
        "",
        dismiss + "\n" + dismiss,
        dismiss + '\nred.ui.message("UNEXPECTED")',
        dismiss + '\nred.storage.set("filters",{})',
        dismiss.replace("project-search-results", "wrong"),
    ):
        src = grant["source"].replace(dismiss, replacement, 1)
        stale.append([dict(grant, source=src), *closed[1:], close])
    for n, probe in enumerate(stale):
        end = exchange(vm, probe)[-1]
        require(
            end.get("error") == "Plugin command failed" and not end.get("effects"),
            f"invalid close {n} {end}",
        )
    dense = exchange(
        vm,
        [
            *start,
            event("result", request_id=1, result=result(True, 500)),
            show(index=500),
            value(None),
            close,
        ],
    )
    require(
        dense[-3] == shown(count=500, index=500) and dense[-1] == dict(id=3, effects=[]), "500 rows"
    )
    return dict(
        invalid=len(invalid), close_rejections=len(stale), empty=True, repeated=True, dense=500
    )


if __name__ == "__main__":
    fixed()
    data = {p: check(host.worker(p)) for p in PROFILES}
    require(data["debug"] == data["release"], "worker profiles differ")
    (WORK / "channel.json").write_text(json.dumps(data, indent=2) + "\n")
    print("Both profiles", data["release"])
