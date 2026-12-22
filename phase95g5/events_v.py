"""Check the sequence visible to a Lua listener in both native terminals."""

import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_v import (
    ROOT,
    WORK,
    PROFILES,
    fixed,
    launch,
    start,
    command,
    wait,
    send,
    keys,
    rows,
    end,
    invoke,
    red,
)
from verify_v import host, verify, require
from verify_g import showing, dismissed
from reference_r import private, snapshot
from cases_r import case
from cases_v import DOC

OBSERVER = """local r=require('red')
local trace={}
local report="-"
local function view(ctx)
  local v=ctx.snapshot.viewport()
  if not v then report="missing";return end
  local i=v.indentation
  local row=v.rows[1]
  report=table.concat({v.width,v.height,v.content_width,v.vtop,v.vleft,v.skipcol,
    v.buffer_index,v.cursor.y,i.shift_width,i.tab_width,row.line,row.indent_width},',')
end
local function mark(t) trace[#trace+1]=t end
r.on("editor:ready",function(ctx) mark("R");view(ctx) end)
r.on("cursor:moved",function(ctx,e)mark("C"..e.y);view(ctx) end)
r.on("viewport:changed",function(ctx,e)
 mark("V"..table.concat({e.buffer_index,e.vtop,e.vleft,e.skipcol,e.width,e.height},","))
 view(ctx)
end)
r.on("editor:resize",function(ctx)mark("Z");view(ctx) end)
r.on("editor:state_restored",function(ctx,e)
 mark("S"..e.cause);view(ctx)
end)
r.on("theme:changed",function(ctx,e)
 mark("T"..e.name..(e.persisted and "+" or "-"));view(ctx)
end)
r.command{name="Trace",run=function(ctx)
 ctx.ui.message(table.concat(trace,"|")..".");trace={}
end}
r.command{name="Meta",run=function(ctx)ctx.ui.message(report)end}
"""


def observe(exe, vm=None, restore=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "a.txt").write_text(DOC * 12)
        (root / "b.txt").write_text("second\n    line\n")
        directory = root / "red/plugins"
        directory.mkdir(parents=True)
        scripts = {
            "observer": OBSERVER,
            "colors": (ROOT / "reference/plugins/theme_browser.lua").read_text(),
        }
        if restore:
            scripts["trial"] = (ROOT / "reference/plugins/session_restore.lua").read_text()
        settings = "wrap = false"
        args = []
        if vm:
            args = ["--plugin-host", str(vm), "--grant-viewport", "observer"]
            if restore:
                args += ["--plugin-state", "store.json", "--grant-restore", "trial"]
        else:
            settings += "\n[plugins]"
        for owner, s in scripts.items():
            (directory / (owner + ".lua")).write_text(s)
            if vm:
                args += ["--plugin", "red/plugins/" + owner + ".lua"]
            else:
                settings += "\n" + owner + '="' + owner + '.lua"'
        if restore:
            saved = snapshot(root, case("restored"))
            if vm:
                private(root, saved, "trial")
            else:
                (root / "red/preferences.json").write_text(
                    json.dumps({"plugin_storage": {"trial:latest": saved}})
                )
        else:
            args += ["a.txt", "b.txt"]
        result = {}
        with launch(exe, root, args, settings=settings) as run:
            start(run)
            if restore:
                wait(run, lambda s: "b.txt" in s[-2] and "2:3" in s[-2])
            time.sleep(0.22)

            def capture(key):
                time.sleep(0.11)
                events = invoke(run, "Trace")
                require(events.endswith("."), f"{key} unexpected trace {events!r}")
                result[key] = [events[:-1], invoke(run, "Meta")]

            capture("restored" if restore else "ready")
            if not restore:
                for key in ["j", "l", "25j", ":bn", "resize", "cancel", "accept"]:
                    if key == ":bn":
                        command(run, "bn")
                        wait(run, lambda s: "b.txt" in s[-2])
                    elif key == "resize":
                        run("resize-window", "-t", "pilot", "-x", "70", "-y", "20")
                        wait(run, lambda s: len(s) == 20)
                    elif key in ("cancel", "accept"):
                        command(run, "ThemeBrowser")
                        wait(run, lambda s: showing(s, "Themes"))
                        keys(run, ["Down"])
                        wait(run, lambda s: any("›" in r and "red-light" in r for r in s))
                        time.sleep(0.12)
                        keys(run, ["Escape" if key == "cancel" else "Enter"])
                        dismissed(run)
                    else:
                        send(run, key)
                    capture(key)
            end(run)
        return result


def trace(exe, vm=None):
    return {**observe(exe, vm), **observe(exe, vm, True)}


def compare_trace(original, actual):
    # Keep the raw traces. Rust can replay the same pair at both inner
    # and outer command boundaries. K1 publishes one state transition.
    projected = {k: list(values) for k, values in original.items()}
    pair = "C0|V1,0,0,0,80,22"
    require(original[":bn"][0] in (pair, pair + "|" + pair), "original buffer events")
    projected[":bn"][0] = pair
    # Red's cached viewport still describes the old terminal after
    # editor:resize. Require the *new* dimensions from the K1 observer.
    for key in ("resize", "cancel", "accept"):
        require(
            original[key][1] in ("80,22,76,0,0,0,1,0,4,4,0,0", "70,18,66,0,0,0,1,0,4,4,0,0"), key
        )
        projected[key][1] = "70,18,66,0,0,0,1,0,4,4,0,0"
    require(
        original["accept"][0] == "Tred-light.json-|Tred-light.json+", "original theme selection"
    )
    projected["accept"][0] = "Tred-light.json-|Tred-light.json-"
    require(projected == actual, str((projected, actual)))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    a, b = [trace(red(m)) for m in PROFILES]
    require(a == b, "original trace drift")
    data = {"rust": a}
    for mode in host.MODES:
        other = trace(host.program(mode), host.worker(mode))
        data[mode] = other
        compare_trace(a, other)
        print(mode, len(other), "event and snapshot comparisons passed")
    verify(info)
    (WORK / "events.json").write_text(json.dumps(data, indent=2) + "\n")
