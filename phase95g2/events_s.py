"""Compare event order through the same Lua listener and both native editors."""

from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_s import WORK, fixed, verify, host, require
from reference_s import PROFILES, red, launch, start, expect, command, keys, send, end, stable
from verify_g import invoke
from cases_s import TEXT

TRACE = """local red=require("red")
local history={}
for _,name in ipairs({"search:highlighted","search:cleared","mode:changed","cursor:moved"}) do
  red.on(name,function(ctx,e)
    if name=="mode:changed" and e.cause=="EnterMode" then return end
    local kind=name=="search:highlighted" and "H" or name=="search:cleared" and "C" or name=="cursor:moved" and "X" or "M"
    history[#history+1]=kind..(e.term or "")..(e.direction or "")..(e.source or e.cause or "")
  end)
end
red.command{name="Trace",run=function(ctx) ctx.ui.message(table.concat(history,"/")) history={} end}
red.command{name="Hide",run=function(ctx) ctx.editor.clear_search_highlight() end}
"""
STEPS = [["/red", "Enter"], ["n"], ["N"], [":noh"], ["?red", "Enter"], ["/cat", "Escape"]]
STEPS += [[":Hide"], [":Hide"], [":noh"], ["2n"]]


def record(exe, vm=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "a.txt").write_text(TEXT)
        (root / "red/plugins").mkdir(parents=True)
        (root / "red/plugins/observer.lua").write_text(TRACE)
        settings = "wrap = false"
        args = []
        if vm:
            args = ["--plugin-host", str(vm), "--grant-search", "observer"]
        else:
            settings += '\n[plugins]\nobserver="observer.lua"'
        traces = []
        with launch(exe, root, [*args, "a.txt"], settings=settings) as run:
            start(run)
            if vm:
                expect(run, "plugin-load red/plugins/observer.lua", "Loaded observer")
            for step in STEPS:
                for op in step:
                    if op.startswith(":"):
                        command(run, op[1:])
                    elif op in ("Enter", "Escape"):
                        keys(run, [op])
                    else:
                        send(run, op)
                    stable(run)
                traces.append(invoke(run, "Trace"))
            end(run)
        return traces


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    original, repeated = [record(red(m)) for m in PROFILES]
    require(
        original == repeated and original[3] == "Cred" and original[6:9] == ["Cred"] * 3,
        "invalid reference trace",
    )
    results = {}
    for mode in host.MODES:
        results[mode] = record(host.program(mode), host.worker(mode))
        require(results[mode] == original, str((mode, results[mode], original)))
        print(mode, len(original), "event traces matched")
    verify(info)
    (WORK / "events.json").write_text(json.dumps(results, indent=2) + "\n")
