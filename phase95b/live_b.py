"""Exercise multi-buffer editing, callbacks and authority through terminal input."""

from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_b import (
    ROOT,
    WORK,
    host,
    flags,
    require,
    verify,
    fixed,
    expect,
    launch,
    invoke,
    command,
    send,
    start,
    rows,
    end,
    wait,
)
from cases_b import edit

BASE = {"a.md": "a👋b\n", "b.md": "two\n"}
PRELUDE = 'local r=require("red")\n'


def lua(name, body):
    return 'r.command{name="' + name + '",run=function(ctx) ' + body + " end}\n"


@contextmanager
def session(exe, worker, source, *commands, extra=(), files=BASE):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        for name, text in files.items():
            (root / name).write_bytes(text.encode())
        (root / "state.lua").write_text(PRELUDE + source)
        args = flags(worker, *("state/" + name for name in commands))
        with launch(exe, root, [*args, *extra, *files]) as run:
            start(run)
            expect(run, "plugin-load state.lua", "Loaded state")
            yield root, run
            end(run)
        for name, text in files.items():
            require((root / name).read_bytes() == text.encode(), "implicit write to " + name)


def permissions(exe, worker):
    source = (
        lua(
            "OnlyHere",
            """local s,e=ctx.documents.snapshot("b.md")
ctx.ui.message(s and "leaked" or e.message)""",
        )
        + lua(
            "Denied",
            """local s,e=ctx.editor.info()
ctx.ui.message(s and "leaked" or e.message)""",
        )
        + """r.command{name="Count",agent=true,result="integer",run=function(ctx)
local info=ctx.snapshot.info()
if info.buffers[1].path~=nil then return 9 end
return #info.buffers
end}
r.command{name="Read",agent=true,result="integer",run=function(ctx)
ctx.buffers.text();return 1 end}"""
    )
    extra = [
        "--grant-documents",
        "state/OnlyHere",
        "--grant-documents",
        "state/Denied",
        "--grant",
        "state/Count",
        "--grant",
        "state/Read",
    ]
    with session(exe, worker, source, "Count", "Read", extra=extra) as (root, run):
        expect(run, "OnlyHere", "document is not open in Red: b.md")
        expect(run, "Denied", "Workspace access denied")
        expect(run, "agent state/Count", "Result: 2")
        expect(run, "agent state/Read", "Read-only violation")
        require("a.md" in rows(run)[-2], "permission failure switched buffers")


def inactive(exe, worker):
    src = lua(
        "Read",
        """local s=ctx.documents.snapshot("b.md").document
local b=ctx.buffers.list()[2]
ctx.ui.message(s.text:sub(1,4).." "..tostring(b.dirty).." "..s.revision)""",
    )
    with session(exe, worker, src, "Read") as (root, run):
        command(run, "bn")
        wait(run, lambda r: "b.md" in r[-2])
        send(run, "iX<Esc>")
        wait(run, lambda r: "Xtwo" in r[0])
        command(run, "bp")
        wait(run, lambda r: "a.md" in r[-2])
        expect(run, "Read", "Xtwo true 1")
        require("a.md" in rows(run)[-2], "inactive snapshot stole focus")
        require((root / "b.md").read_text() == "two\n", "implicit write")


def cross_undo(exe, worker):
    src = (
        lua(
            "Mark",
            edit("b.md") + """
assert(action)
ctx.buffers.open(1)
ctx.ui.message("ready")""",
        )
        + lua(
            "Inspect",
            """local h=ctx.documents.history("workspace")
local row=h.entries[1]
ctx.ui.message(h.total.." "..row.origin.name.." "..row.buffer_id.." "..row.label)""",
        )
    )
    with session(exe, worker, src, "Mark", "Inspect") as (_, run):
        expect(run, "Mark", "ready")
        expect(run, "Inspect", "1 state 2 Note")
        require("a.md" in rows(run)[-2], "wrong active document")
        command(run, "bn")
        wait(run, lambda s: "Xtwo" in s[0] and "[+]" in s[-2])
        send(run, "u")
        wait(run, lambda s: "Xtwo" not in s[0] and "two" in s[0] and "[+]" not in s[-2])
        run("send-keys", "-t", "pilot", "C-r")
        wait(run, lambda s: "Xtwo" in s[0] and "[+]" in s[-2])


def panes(exe, worker):
    src = lua(
        "Views",
        """local w=ctx.editor.windows().windows
local active,other
for _,v in ipairs(w) do
  if v.active then active=v else other=v end
end
if #w==1 then ctx.ui.message("only "..active.document_id);return end
assert(active.window_id~=other.window_id and active.width>0 and other.width>0)
ctx.ui.message("pair "..active.document_id..":"..other.document_id)""",
    )
    with session(exe, worker, src, "Views") as (_, run):
        expect(run, "Views", "only 1")
        command(run, "vsplit b.md")
        wait(run, lambda s: "two" in s[0] and "a👋b" in s[0])
        expect(run, "Views", "pair 2:1")
        run("send-keys", "-t", "pilot", "C-w", "w")
        wait(run, lambda s: "a.md" in s[-2])
        expect(run, "Views", "pair 1:2")
        command(run, "close")
        wait(run, lambda s: "two" not in s[0] or "a👋b" not in s[0])
        require(invoke(run, "Views").startswith("only "), "stale split")


def selection(exe, worker):
    src = lua(
        "Selection",
        """local s=ctx.editor.selection()
assert(s.start.x>=0 and s["end"].x>=0)
ctx.ui.message(s.buffer_index..":"..s.start.y..":"..s["end"].y)""",
    )
    with session(exe, worker, src, "Selection", extra=["--helix"]) as (_, run):
        send(run, "l")
        wait(run, lambda s: s[-2].endswith("1:2"))
        expect(run, "Selection", "0:0:0")


def callbacks(exe, worker):
    src = lua(
        "Query",
        """ctx.editor.cursor(function(c)
  ctx.ui.message("row "..c.y)
  ctx.buffers.text(1,2,function(data)ctx.ui.message("chars "..#data.text)end)
end)
ctx.editor.info(function(info)ctx.ui.message("count "..#info.buffers) end)
ctx.ui.message("start")""",
    )
    with session(exe, worker, src, "Query") as (_, run):
        expect(run, "Query", "start | row 0 | count 2 | chars 0")


def lifecycle(exe, worker):
    src = """local order={}
local function log(s) table.insert(order,s) end
r.on("editor:ready",function()log("R") end)
r.on("mode:changed",function(_,e)log(e.to:sub(1,1)) end)
r.on("buffer:changed",function(_,e)
    assert(e.text==nil and e.revision~=nil and e.buffer_id~=nil)
    log("E"..e.revision)
end)
r.on("window:buffer_changed",function(_,e)log("B"..e.buffer_index) end)
r.on("file:reloaded",function()log("L") end)
""" + lua("Events", 'ctx.ui.message(table.concat(order,"/"))')
    with session(exe, worker, src) as (_, run):
        send(run, "iX<Esc>")
        wait(run, lambda s: "Xa" in s[0])
        command(run, "bn")
        wait(run, lambda s: "b.md" in s[-2])
        command(run, "e!")
        wait(run, lambda s: not s[-1].startswith(":"))
        expect(run, "Events", "R/I/E1/N/B1/L")


def delayed(exe, action):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        for name, text in BASE.items():
            (root / name).write_text(text)
        probe = root / "probe"
        probe.write_text(
            f"#!{sys.executable} -B\n" + (ROOT / "phase95/delayed.py").read_text().split("\n", 1)[1]
        )
        probe.chmod(0o700)
        (root / "Delay.lua").write_text("-- fixture")
        with launch(exe, root, flags(probe, "Delay/Delay") + list(BASE)) as run:
            start(run)
            expect(run, "plugin-load Delay.lua", "Loaded Delay")
            command(run, "Delay")
            deadline = time.monotonic() + 2
            while not (root / "started").exists():
                require(time.monotonic() < deadline, "command stalled")
                time.sleep(0.01)
            if action == "switch-back":
                for cmd, name in [("bn", "b.md"), ("bp", "a.md")]:
                    command(run, cmd)
                    wait(run, lambda r: name in r[-2])
            elif action == "reload":
                command(run, "e!")
                wait(run, lambda s: not s[-1].startswith(":"))
            elif action == "edit":
                send(run, "iX<Esc>")
                wait(run, lambda r: "Xa" in r[0], seconds=1.5)
            (root / "release").touch()
            wait(run, lambda s: s[-1].strip() == "Document changed")
            end(run, "wq")
        require(
            (root / "a.md").read_text() == ("X" if action == "edit" else "") + BASE["a.md"],
            "delayed write",
        )
        require((root / "b.md").read_text() == BASE["b.md"], "wrong file")


def example(exe, worker):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        for path, text in BASE.items():
            (root / path).write_text(text)
        names = ["PeekBuffer", "OtherBuffer", "WorkspaceSummary"]
        args = flags(worker, *("workspace/" + n for n in names))
        plugin = ROOT / "examples/plugins/workspace.lua"
        with launch(exe, root, [*args, "--plugin", str(plugin), *BASE]) as run:
            start(run)
            wait(run, lambda screen: "Loaded workspace" in screen[-1])
            expect(run, "PeekBuffer", "b.md | clean | 4 bytes | rev 0")
            expect(run, "OtherBuffer", "Switched to b.md")
            send(run, "iX<Esc>")
            wait(run, lambda screen: "Xtwo" in screen[0])
            expect(run, "WorkspaceSummary", "2 open | 1 modified | 1 edit")
            expect(run, "OtherBuffer", "Switched to a.md")
            expect(run, "PeekBuffer", "b.md | modified | 5 bytes | rev 1")
            require("a.md" in rows(run)[-2], "preview moved focus")
            end(run)
        require((root / "b.md").read_text() == BASE["b.md"], "example saved implicitly")


CHECKS = (permissions, inactive, cross_undo, panes, selection, callbacks, lifecycle, example)
DELAYS = ("switch-back", "reload", "edit")


def checks(exe, worker):
    report = []
    for fn in CHECKS:
        fn(exe, worker)
        report.append(fn.__name__)
    for action in DELAYS:
        delayed(exe, action)
        report.append(action)
    return report


if __name__ == "__main__":
    fixed()
    data = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(data)
    reports = {}
    for mode in host.MODES:
        reports[mode] = checks(host.program(mode), host.worker(mode))
        print(mode, len(reports[mode]), "interactive journeys passed", flush=True)
    verify(data)
    (WORK / "live.json").write_text(json.dumps(reports, indent=2) + "\n")
