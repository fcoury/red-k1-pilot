"""Drive the VM's actual framed channel without a terminal."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_d import host, require
from wire import run

SOURCE = """local red=require("red")
red.command{name="Demo",run=function(ctx)
    local chosen=ctx.ui.pick({{text="A",key="first"},{text="A",key="second"}},{label="text"})
    if not chosen then ctx.ui.message("cancelled");return end
    local name=ctx.ui.input{title="Name",initial=chosen.key}
    if not name then return end
    if ctx.ui.confirm{title="Confirm",message=name} then
        ctx.ui.open_composer("Body", name, red.array(), {submitted=ctx.ui.message})
    end
end}
red.command{name="Callback",run=function(ctx)
    local item={id="1",label="Row",data={value="before"}}
    local picker=ctx.ui.picker{title="Test",items={item},selected=function(v)
        ctx.ui.message(v.data.value)
    end}
    picker:status("Working")
    picker:select("1")
    item.data.value="after"
end}
"""


def check(exe):
    load = dict(id=1, op="load", source=SOURCE, owner="demo", language="lua")
    call = dict(id=2, op="command", name="Demo")

    def reply(n, v):
        return dict(id=2, call=n, response=dict(ok=True, value=v))

    results = run(exe, [load, call, reply(1, 2), reply(2, "雪"), reply(3, True), reply(4, "done")])
    require(len(results) == 6, "missing nested call")
    rows = [dict(id=str(i), label="A", detail="") for i in (1, 2)]
    for i, (method, params) in enumerate(
        [
            (
                "OpenPicker",
                dict(title="Choose", items=rows, selection="", query="", placeholder="", status=""),
            ),
            ("OpenInput", dict(title="Name", initial="second")),
            ("OpenConfirm", dict(title="Confirm", message="雪", accept="Accept", cancel="Cancel")),
            ("OpenComposer", dict(title="Body", initial="雪", history=[])),
        ],
        1,
    ):
        require(results[i] == dict(id=2, call=i, method=method, params=params), str(results[i]))
    require(results[-1] == dict(id=2, effects=[["Print", "done"]]), "missing composer callback")
    for bad in [reply(2, 1), dict(reply(1, 1), id=5), reply(1, 0), reply(1, 3), reply(1, "1")]:
        result = run(exe, [load, call, bad])
        require(
            result[-1] == dict(id=2, error="Plugin command failed", effects=[]), "unchecked reply"
        )
    cancelled = run(exe, [load, call, reply(1, None)])
    require(cancelled[-1] == dict(id=2, effects=[["Print", "cancelled"]]), "bad cancellation")
    _, picker, done = run(exe, [load, dict(call, name="Callback"), reply(1, 1)])
    require(
        picker["params"]["selection"] == "1" and picker["params"]["status"] == "Working",
        "missing update",
    )
    require(picker["params"]["items"] == [dict(id="1", label="Row", detail="")], "private row data")
    require(done == dict(id=2, effects=[["Print", "before"]]), "callback data changed")


if __name__ == "__main__":
    for profile in ("debug", "release"):
        check(host.worker(profile))
        print(
            profile, "dialog requests, callback identity, cancellation and invalid replies passed"
        )
