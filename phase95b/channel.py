"""Test real worker request names, scoped captures and callback ordering."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_b import host, require
from wire import run

SCRIPT = """local r=require("red")
r.command{name="Check", run=function(ctx)
    local labels={}
    ctx.editor.cursor(function(value)
        ctx.ui.message("cursor "..value.x)
        ctx.buffers.text(1,3,function(data) ctx.ui.message(data.text) end)
    end)
    ctx.editor.info(function(info) ctx.ui.message("active "..info.buffers[1].id) end)
    ctx.ui.message("handler")
end}
"""


def test(exe):
    load = dict(id=1, op="load", owner="state", language="lua", source=SCRIPT)
    call = dict(id=2, op="command", name="Check", args="", info={})
    payloads = [{"x": 3, "y": 1}, {"buffers": [{"id": 2}]}, {"text": "hello"}]
    replies = [
        dict(id=2, call=i, response=dict(ok=True, value=v)) for i, v in enumerate(payloads, 1)
    ]
    catalog, *steps = run(exe, [load, call, *replies])
    require(catalog["commands"][0]["name"] == "Check", "inactive")
    for i, (method, params) in enumerate(
        [
            ("GetCursorPosition", {}),
            ("GetEditorInfo", {}),
            ("GetBufferText", dict(start_line=1, end_line=3)),
        ],
        1,
    ):
        require(steps[i - 1] == dict(id=2, call=i, method=method, params=params), f"step {i}")
    wanted = [["Print", text] for text in ["handler", "cursor 3", "active 2", "hello"]]
    require(steps[3:] == [dict(id=2, effects=wanted)], "callback order")
    stale = dict(replies[0], call=3)
    broken = run(exe, [load, call, stale])
    require(
        len(broken) == 3 and broken[-1]["error"] == "Plugin command failed", "accepted stale reply"
    )


if __name__ == "__main__":
    for mode in ("debug", "release"):
        test(host.worker(mode))
        print(mode, "framing, callbacks, stale response rejection passed")
