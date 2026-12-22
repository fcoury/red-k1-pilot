"""Check the Lua adapter and replay the same notification payloads in the Red CLI."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_f import ROOT, WORK, host, require
from reference_f import encode, environment, PROFILES
from wire import run

SUBMIT = """local red=require("red")
red.command{name="Ask",run=function(ctx)
    local _,err=ctx.agent.submit("hello","local only")
    ctx.ui.message(err and err.message or "ok")
end}
red.command{name="Prompt",run=function(ctx)ctx.agent.prompt("1","next")end}
red.command{name="Stop",run=function(ctx)ctx.agent.stop()end}
red.command{name="Cancel",run=function(ctx)ctx.agent.cancel("1")end}
red.command{name="Reset",run=function(ctx)ctx.agent.reset(false)end}
red.command{name="Close",run=function(ctx)ctx.agent.close_session("1")end}
"""
WATCH = """local red=require("red")
local log=""
red.on("agent:session_created",function(_,e)log=log.."S"..e.session_id end)
red.on("agent:turn_started",function(_,e)log=log.."/T"..e.turn_id end)
red.on("agent:update",function(_,e)log=log.."+"..e.text end)
red.on("agent:message_completed",function(_,e)log=log.."="..e.text end)
red.on("agent:completed",function(_,e)log=log.."/"..e.stop_reason end)
red.on("agent:cancelled",function(_,e)log=log.."/stop" end)
red.on("agent:error",function(_,e)log=log.."/"..e.message end)
red.command{name="Report",run=function(ctx)
    local text="["..log.."]"
    ctx.ui.message(text)
    return text
end}
"""


def requests(exe):
    load = dict(id=1, op="load", language="lua", source=SUBMIT, owner="plugin")
    for name, method, params in [
        ("Ask", "AgentSubmit", dict(text="hello", transcript="local only")),
        ("Prompt", "AgentPrompt", dict(session_id="1", text="next")),
        ("Stop", "AgentStop", {}),
        ("Cancel", "AgentCancel", dict(session_id="1")),
        ("Reset", "AgentReset", dict(start=False)),
        ("Close", "AgentCloseSession", dict(session_id="1")),
    ]:
        call = dict(id=2, op="command", name=name)
        reply = dict(id=2, call=1, response=dict(ok=True, value=None))
        _, ask, final = run(exe, [load, call, reply])
        require(ask == dict(id=2, call=1, method=method, params=params), str(ask))
        require(
            final == dict(id=2, effects=[["Print", "ok"]] if name == "Ask" else []),
            "wrong completion",
        )
        _, _, failed = run(exe, [load, call, dict(reply, call=2)])
        require(failed.get("error") == "Plugin command failed", "stale grant answer accepted")
        if name == "Ask":
            denied = dict(reply, response=dict(ok=False, error="Agent access denied"))
            require(
                run(exe, [load, call, denied])[-1]["effects"] == [["Print", "Agent access denied"]],
                "denial",
            )


def sequence(mode):
    steps = [
        ("session_created", {}),
        ("turn_started", dict(turn_id="1")),
        ("update", dict(text="hi")),
        ("update", dict(text="雪")),
        ("message_completed", dict(text="hi雪")),
        ("completed", dict(stop_reason="completed")),
        ("turn_started", dict(turn_id="2")),
        ("cancelled", {}),
        ("completed", dict(stop_reason="interrupted")),
        ("error", dict(message="offline")),
    ]
    events = [
        dict(event="agent:" + name, payload=dict(session_id="1", **extra)) for name, extra in steps
    ]
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        p = Path(d)
        (p / "watch.lua").write_text(WATCH)
        (p / "assistant.lua").write_bytes((ROOT / "examples/agent/assistant.lua").read_bytes())
        (p / "events.json").write_bytes(encode(dict(steps=events + [dict(command="Report")])))

        def original(*args):
            proc = subprocess.run(
                [ROOT / ".work/bin" / mode / "red", "plugin", *args, "--json"],
                cwd=p,
                env=environment(p),
                capture_output=True,
                timeout=10,
                check=True,
            )
            return json.loads(proc.stdout)["data"]

        original("check", "assistant.lua")
        expected = original("try", "watch.lua", "--fixture", "events.json")["result"]
    frames = [dict(id=1, op="load", language="lua", source=WATCH, owner="watch")]
    frames.extend(
        dict(id=i, op="event", name=e["event"], payload=e["payload"])
        for i, e in enumerate(events, 2)
    )
    frames.append(dict(id=len(frames) + 1, op="command", name="Report"))
    results = run(host.worker(mode), frames)
    require(expected == "[S1/T1+hi+雪=hi雪/completed/T2/stop/interrupted/offline]", expected)
    require(results[-1]["effects"] == [["Print", expected]], "notification mismatch")


if __name__ == "__main__":
    for mode in PROFILES:
        requests(host.worker(mode))
        sequence(mode)
        print(mode, "grants, command frames, stale replies and 10 Red notification payloads passed")
