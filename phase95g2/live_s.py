"""Search privacy, dispatch, cleanup and delayed replies in the production editor."""

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_s import HERE, WORK, host, require, verify, fixed
from reference_s import PLUGIN, start, launch, send, keys, command, rows, stable, expect, end
from verify_g import wait, invoke

DOC = "red one RED\ncat red dog\nend red\n"
TAP = """local red=require("red")
local calls={}
local function add(value) calls[#calls+1]=value end
red.on("search:highlighted",function(ctx,e)
  add(e.source.."/"..e.direction.."/"..(e.term or "private"))
end)
red.on("search:cleared",function(ctx,e)
  add("clear/"..(e.term or "private"))
end)
red.command{name="READ",run=function(ctx)
  ctx.ui.message(#calls==0 and "empty" or table.concat(calls,"|"))
  calls={}
end}
"""
CLEAR = """local red=require("red")
red.command{name="Hide",run=function(ctx)
  local count=select("#",ctx.editor.clear_search_highlight())
  ctx.ui.message("arity="..count)
end}
red.command{name="Tool",agent=true,result="integer",run=function(ctx)
  ctx.editor.clear_search_highlight()
  return 1
end}
"""


def painted(run):
    return any("m" in ink or "M" in ink for _, ink in stable(run)["body"])


def search(run, query="/red"):
    send(run, query)
    wait(run, lambda s: s[-1].strip() == query)
    keys(run, ["Enter"])
    wait(run, lambda s: "NORMAL" in s[-2])
    require(painted(run), "missing matches")


def tap(root, run):
    for owner in ("allowed", "other"):
        (root / (owner + ".lua")).write_text(TAP.replace("READ", "Read" + owner))
        expect(run, "plugin-load " + owner + ".lua", "Loaded " + owner)
    for key, prefix in [
        ("*", "SearchWordUnderCursor/Forward/"),
        ("N", "RepeatSearchOpposite/Forward/"),
        ("n", "RepeatSearch/Forward/"),
    ]:
        send(run, key)
        require(painted(run), "missing highlight for " + key)
        expect(run, "Readallowed", prefix + "red")
        expect(run, "Readother", prefix + "private")
    search(run, "?red")
    expect(run, "Readallowed", "CommitSearch/Backward/red")
    expect(run, "Readother", "CommitSearch/Backward/private")
    command(run, "noh")
    require(not painted(run), "noh left highlights")
    expect(run, "Readallowed", "clear/red")
    expect(run, "Readother", "clear/private")


def permission(root, run):
    (root / "try.lua").write_text(CLEAR)
    expect(run, "plugin-load try.lua", "Loaded try")
    search(run)
    expect(run, "agent try/Tool", "Read-only violation")
    require(painted(run), "agent suppressed search")
    expect(run, "Hide", "arity=1")
    require(not painted(run), "command did not clear")
    send(run, "n")
    require(painted(run), "repeat forgot term")


def lifetime(root, run):
    expect(run, "plugin-load cool_search.lua", "Loaded cool_search")
    search(run)
    expect(run, "plugin-unload cool_search", "Unloaded cool_search")
    send(run, "j")
    require(painted(run), "unloaded plugin acted")
    expect(run, "plugin-load cool_search.lua", "Loaded cool_search")
    send(run, "n")
    require(painted(run), "new plugin not ready")
    (root / "cool_search.lua").write_text("broken(")
    expect(run, "plugin-reload cool_search", "Plugin load failed")
    send(run, "j")
    require(not painted(run), "failed reload replaced listener")
    (root / "cool_search.lua").write_bytes(PLUGIN.read_bytes())
    expect(run, "plugin-reload cool_search", "Loaded cool_search")
    send(run, "n")
    require(painted(run), "reload lost search")
    send(run, "h")
    require(not painted(run), "replacement failed to clear")


def changed(root, run):
    search(run)
    (root / "a.txt").write_text("xx red\nonly one\n")
    command(run, "e!")
    wait(run, lambda s: "xx red" in s[0])
    send(run, "n")
    state = stable(run)
    require(
        state["position"] == "1:4" and len(state["body"]) == 2 and painted(run), "stale reload map"
    )
    send(run, "iX<Esc>")
    wait(run, lambda s: "xx Xred" in s[0])
    send(run, "n")
    require(stable(run)["position"] == "1:5", "stale edit map")
    send(run, "u")
    wait(run, lambda s: "xx red" in s[0])
    send(run, "n")
    require(stable(run)["position"] == "1:4", "stale undo map")


def slow(root, run, name):
    (root / "slow.lua").write_text("-- test peer")
    expect(run, "plugin-load slow.lua", "Loaded slow")
    search(run)
    wait(run, lambda s: (root / "waiting").exists())
    if name == "draft":
        send(run, "/cat")
        wait(run, lambda s: s[-1].strip() == "/cat")
    else:
        search(run, "/cat")
    (root / "release").touch()
    wait(run, lambda s: (root / "reply").exists())
    state = stable(run)
    require(
        state["position"] == "2:1" and any("M" in ink for _, ink in state["body"]),
        "late clear retargeted",
    )
    if name == "draft":
        require(state["query"] == "/cat", "draft lost")
        keys(run, ["Escape"])
        wait(run, lambda s: "NORMAL" in s[-2])


def paste(root, run):
    send(run, "/")
    wait(run, lambda s: s[-1].strip() == "/")
    run("send-keys", "-t", "pilot", "Escape", "[200~red", "Escape", "[201~")
    wait(run, lambda s: s[-1].strip() == "/red")
    keys(run, ["Enter"])
    require(stable(run)["position"] == "2:5" and painted(run), "paste went to document")
    send(run, "/[")
    keys(run, ["Enter"])
    state = stable(run)
    require(
        state["mode"] == "NORMAL" and state["error"] == "invalid search pattern", "invalid regex"
    )
    search(run)


def budget(root, run):
    # Each short match first scans the suffix. A stopped query must
    # reveal no partial ranges, and a different pattern must still work.
    send(run, "/")
    wait(run, lambda s: s[-1].strip() == "/")
    run("send-keys", "-t", "pilot", "Escape", "[200~a+b|a", "Escape", "[201~", "Enter")
    state = wait(run, lambda s: "Search time limit exceeded" in s[-1])
    require("1:1" in state[-2] and not painted(run), "partial results escaped")
    search(run, "/needle")
    require(stable(run)["position"] == "2:1", "failed to recover")


def check(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        text = "a" * 160000 + "\nneedle\n" if name == "budget" else DOC
        (root / "a.txt").write_text(text)
        (root / "cool_search.lua").write_bytes(PLUGIN.read_bytes())
        delayed = name in ("draft", "new-search")
        if delayed:
            vm = root / "probe"
            vm.write_text(f"#!{sys.executable} -ISB\n" + (HERE / "probe_s.py").read_text())
            vm.chmod(0o700)
        flags = ["--plugin-host", str(vm), "--grant-search", "allowed", "--grant", "try/Tool"]
        with launch(exe, root, [*flags, "a.txt"]) as run:
            start(run)
            if delayed:
                slow(root, run, name)
            else:
                CHECKS[name](root, run)
            require("[+]" not in rows(run)[-2], "unexpected dirty buffer")
            end(run)
        wanted = "xx red\nonly one\n" if name == "changed" else text
        require((root / "a.txt").read_text() == wanted, "unexpected write")
        return name


CHECKS = {f.__name__: f for f in [tap, permission, lifetime, changed, paste, budget]}
ALL = [*CHECKS, "draft", "new-search"]
if __name__ == "__main__":
    fixed()
    results = {}
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(
                pool.map(lambda n: check(host.program(mode), host.worker(mode), n), ALL)
            )
        print(mode, results[mode], flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
