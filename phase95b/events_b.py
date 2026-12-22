"""Observe callback order at the editor boundary using two Lua commands."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference import PROFILES, WORK, environment, encode, red
from cases_b import edit
from verify_b import flags, require, launch, start, expect, invoke, end, rows, host

WATCH = """local red=require("red")
local log={}
local function add(text) table.insert(log,text) end
red.on("editor:ready",function() add("ready") end)
red.on("window:buffer_changed",function(_,e)
    add("switch"..e.buffer_index.."@"..e.window_id..":"..e.cause)
end)
red.on("cursor:moved",function(_,e)
    add("move"..e.from.x..">"..e.x..":"..e.lsp_character..":"..e.mode)
end)
red.on("buffer:changed",function(_,e)
    add("edit"..e.buffer_id..":"..e.revision..":"..e.line_count)
end)
red.command{name="Go", run=function(ctx)
%s
    ctx.ui.message("done")
end}
red.command{name="Report", run=function(ctx)
    local value=table.concat(log,"|")
    ctx.ui.message(value)
    return value
end}
"""

FILES = {"a.txt": "a👋b\n", "b.md": "foo\n"}


def cases():
    yield "switch", WATCH % "ctx.buffers.open(2)"
    yield "move-then-switch", WATCH % "ctx.editor.set_cursor_position(2,0);ctx.buffers.open(2)"
    yield "other-apply", WATCH % edit("b.md")
    yield "active-apply", WATCH % edit("a.txt")
    yield "observer-undo", WATCH % (
        edit("a.txt") + "\n ctx.documents.undo{path=d.path,transaction_id=action.transaction_id}"
    )


def setup(root, source):
    (root / "watch.lua").write_text(source)
    for path, text in FILES.items():
        (root / path).write_text(text)


def original(profile, source):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        setup(root, source)
        fixture = dict(
            buffers=[dict(name=k, text=v) for k, v in FILES.items()], steps=[dict(command="Report")]
        )
        (root / "data.json").write_bytes(encode(fixture))
        p = subprocess.run(
            [red(profile), "plugin", "try", "watch.lua", "Go", "--fixture", "data.json", "--json"],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=10,
            check=True,
        )
        data = json.loads(p.stdout)["data"]
        require(data["finished"] and not data["pending"], "unfinished callbacks")
        return data["result"]


def candidate(exe, worker, source):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        setup(root, source)
        with launch(exe, root, flags(worker, "watch/Go") + list(FILES)) as run:
            start(run)
            expect(run, "plugin-load watch.lua", "Loaded watch")
            expect(run, "Go", "done")
            value = invoke(run, "Report")
            end(run)
        for path, text in FILES.items():
            require((root / path).read_text() == text, "unexpected write")
        return value


def references():
    ref = {}
    for name, source in cases():
        values = [original(p, source) for p in PROFILES for _ in range(2)]
        require(len(set(values)) == 1, f"event ordering varied for {name}")
        ref[name] = values[0]
    return ref


if __name__ == "__main__":
    from verify_b import verify, fixed

    fixed()
    data = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(data)
    results = {"reference": references()}
    for mode in host.MODES:
        result = {
            name: candidate(host.program(mode), host.worker(mode), source)
            for name, source in cases()
        }
        require(
            result == results["reference"],
            f"event order: {mode} {result!r} differs from {results['reference']!r}",
        )
        results[mode] = result
        print(mode, len(result), "callback traces matched", flush=True)
    verify(data)
    (WORK / "events.json").write_text(json.dumps(results, indent=2) + "\n")
