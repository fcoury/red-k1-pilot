"""Exercise terminal behavior, real tool permissions and scoped service lifetimes."""

from pathlib import Path
import sys
import json
import os
import shutil
import subprocess
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_e import (
    SEARCHING,
    WORK,
    ROOT,
    HERE,
    host,
    verify,
    fixed,
    require,
    tool,
    launch,
    start,
    keys,
    command,
    send,
    rows,
    wait,
    end,
    expect,
    invoke,
    reported,
)
from reference_e import PROFILES, TEMPLATES, red, encode, environment
from verify_d import showing

EXAMPLES = ROOT / "examples/services"
PRELUDE = 'local red=require("red")\n'
DOC = "document\n"
PROCESS = "--grant-process"
FILES = "--grant-files"


def cmd(name, body):
    return 'red.command{name="' + name + '",run=function(ctx)\n' + body + "\nend}\n"


def flags(vm, *more):
    return ["--plugin-host", str(vm), "--root", "project", *more, "project/doc.md"]


def listen(exe, vm, root, body, *more):
    (root / "demo.lua").write_text(PRELUDE + body)
    return launch(exe, root, flags(vm, "--plugin", "demo.lua", *more))


def ready(run, name="demo"):
    start(run)
    wait(run, lambda s: s[-1].strip() == "Loaded " + name)


def notice(run, text):
    return wait(run, lambda s: s[-1].strip() == text)


def until(predicate):
    limit = time.monotonic() + 5
    while time.monotonic() < limit:
        if predicate():
            return
        time.sleep(0.02)
    raise RuntimeError("provider did not reach expected state")


def check_templates():
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        for p in PROFILES:
            for name, copy, cmds, expected, fixture in [
                (
                    "debounce",
                    "debounce",
                    [],
                    "Cursor mode Normal",
                    dict(
                        steps=[
                            dict(event="cursor:moved", payload={"mode": "Insert"}),
                            dict(advance_ms=10),
                            dict(event="cursor:moved", payload={"mode": "Normal"}),
                            dict(advance_ms=40),
                        ]
                    ),
                ),
                (
                    "process",
                    "version",
                    ["GitVersion"],
                    "fixture git",
                    dict(
                        processes=["git"],
                        steps=[
                            dict(process="git", value=dict(type="stdout", line="fixture git")),
                            dict(process="git", value=dict(type="exit", code=0)),
                        ],
                    ),
                ),
            ]:
                source = (TEMPLATES / (name + ".lua")).read_bytes()
                require(
                    source == (EXAMPLES / (copy + ".lua")).read_bytes(), "template source drift"
                )
                (root / "demo.lua").write_bytes(source)
                (root / "input.json").write_bytes(encode(fixture))
                out = subprocess.run(
                    [
                        red(p),
                        "plugin",
                        "try",
                        "demo.lua",
                        *cmds,
                        "--fixture",
                        "input.json",
                        "--json",
                    ],
                    cwd=root,
                    env=environment(root),
                    capture_output=True,
                    check=True,
                    timeout=9,
                )
                data = json.loads(out.stdout)["data"]
                require(
                    data["calls"].count("Print") == 1
                    and not data["timers"]
                    and data["screen"][-1].strip() == expected,
                    "upstream template",
                )


def templates(exe, vm, root):
    for script in ("debounce", "version"):
        shutil.copyfile(EXAMPLES / (script + ".lua"), root / (script + ".lua"))
    args = flags(
        vm,
        PROCESS,
        "version/git=/usr/bin/git",
        "--process-arg",
        "--version",
        "--plugin",
        "debounce.lua",
        "--plugin",
        "version.lua",
    )
    git = subprocess.check_output(
        ["/usr/bin/git", "--version"], env=environment(root), cwd=root, text=True
    ).strip()
    with launch(exe, root, args) as run:
        ready(run, "version")
        send(run, "lll")
        state = notice(run, "Cursor mode Normal")
        require("1:4" in state[-2], "cursor blocked")
        command(run, "GitVersion")
        notice(run, git)
        command(run, "GitVersion")
        notice(run, git)
        end(run)


def workspace(exe, vm, root):
    (root / "workspace.lua").write_bytes((EXAMPLES / "workspace.lua").read_bytes())
    (root / "project/lib").mkdir()
    (root / "project/lib/demo.txt").write_text("one\n雪 sample hit\n")
    with launch(
        exe,
        root,
        flags(
            vm,
            "--plugin",
            "workspace.lua",
            FILES,
            "workspace/FindText",
            FILES,
            "workspace/BrowseFolder",
        ),
    ) as run:
        ready(run, "workspace")
        command(run, "BrowseFolder")
        wait(
            run, lambda s: showing(s, "Workspace") and any("›" in row and "lib" in row for row in s)
        )
        keys(run, ["Enter"])
        notice(run, "directory ./lib")
        command(run, "FindText")
        wait(run, lambda s: showing(s, "Find in workspace"))
        send(run, "sample")
        keys(run, ["Enter"])
        wait(run, lambda s: showing(s, "Matches") and "lib/demo.txt:2:5" in "".join(s))
        keys(run, ["Enter"])
        state = notice(run, "lib/demo.txt:2:5")
        require("doc.md" in state[-2] and "[+]" not in state[-2], "search changed focus")
        end(run)


def denied(exe, vm, root):
    probe = tool(root, 'from pathlib import Path\nPath("started").touch()\n')
    body = cmd(
        "Run",
        """local id,e=ctx.process.spawn{command="tool",args={"wanted"}}
ctx.ui.message(e and e.message or "ran")""",
    )
    for extra in [
        [],
        [PROCESS, "other/tool=" + str(probe), "--process-arg", "wanted"],
        [PROCESS, "demo/tool=" + str(probe), "--process-arg", "other"],
        [PROCESS, "demo/tool=" + str(probe)],
        ["--grant-workspace", "demo/Run", FILES, "demo/Run"],
    ]:
        with listen(exe, vm, root, body, *extra) as run:
            ready(run)
            expect(run, "Run", "Process access denied")
            end(run)
    require(not (root / "project/started").exists(), "ungranted spawn")


def denied_read(exe, vm, root):
    body = cmd(
        "Read",
        """local data,e=ctx.workspace.list_directory(".")
ctx.ui.message(e and e.message or "read")""",
    )
    with listen(exe, vm, root, body, "--grant-workspace", "demo/Read", FILES, "demo/Other") as run:
        ready(run)
        expect(run, "Read", "File access denied")
        end(run)


def private_files(exe, vm, root):
    p = root / "project"
    outside = root / "outside"
    outside.mkdir()
    (outside / "hidden").write_text("secret")
    (p / "link").symlink_to(outside)
    (p / ".ignore").write_text("skip.txt\n")
    (p / "skip.txt").write_text("secret")
    (p / "binary").write_bytes(b"secret\0more")
    (p / ".hidden").write_text("secret")
    (p / "store.json").write_text('{"red_plugin_state":1,"owners":{"demo":{"label":"secret"}}}')
    (p / "store.json").chmod(0o600)
    os.mkfifo(p / "pipe")
    body = cmd(
        "Read",
        """local results={}
for _,p in ipairs({"../outside","link","/","./../outside"}) do
 local v,e=ctx.workspace.list_directory(p)
 table.insert(results,e and "denied" or "leaked")
end
local q=ctx.workspace.search_content{pattern="secret",regex=false}
local d=ctx.workspace.list_directory(".")
for _,entry in ipairs(d.entries) do assert(entry.name~="store.json" and entry.name~="link") end
ctx.ui.message(table.concat(results,"/").."/"..q.total)""",
    )
    with listen(
        exe, vm, root, body, FILES, "demo/Read", "--plugin-state", "project/store.json"
    ) as run:
        ready(run)
        expect(run, "Read", "denied/denied/denied/denied/0")
        end(run)


def timers(exe, vm, root):
    body = """red.on("timeout:callback",function(ctx,e)ctx.ui.message("stale")end)\n"""
    body += cmd("Wait", 'ctx.time.set_timeout(420);ctx.ui.message("scheduled")')
    body += cmd("Log", 'ctx.ui.message("ok")')
    with listen(exe, vm, root, body) as run:
        ready(run)
        expect(run, "Wait", "scheduled")
        expect(run, "plugin-reload demo", "Loaded demo")
        expect(run, "Log", "ok")
        time.sleep(0.52)
        expect(run, "plugin-log", "ok")
        expect(run, "Wait", "scheduled")
        (root / "demo.lua").write_text("invalid lua =")
        expect(run, "plugin-reload demo", "Plugin load failed")
        notice(run, "stale")
        expect(run, "Wait", "scheduled")
        expect(run, "plugin-unload demo", "Unloaded demo")
        time.sleep(0.52)
        expect(run, "plugin-log", "scheduled")
        end(run)


def delayed(root):
    return tool(
        root,
        """import os,time
from pathlib import Path
Path("worker.pid").write_text(str(os.getpid()))
print("ready",flush=True)
while not Path("release").is_file(): time.sleep(.01)
print("late",flush=True)
""",
    )


JOB = (
    """local handle
local function output(ctx,e)
 if e.type=="stdout" then ctx.ui.message(e.line) end
 if e.type=="exit" then ctx.ui.message("exit "..red.json.encode(e.code)) end
end
"""
    + cmd(
        "Go",
        """handle=ctx.process.stream({command="provider"},output)
ctx.ui.message("started")""",
    )
    + cmd("Stop", 'handle:stop();ctx.ui.message("stopping")')
)


def stopped(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def lifecycle(exe, vm, root):
    path = delayed(root)
    p = root / "project"
    with listen(exe, vm, root, JOB, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        for op in ("stop", "reload", "unload", "quit"):
            command(run, "Go")
            notice(run, "ready")
            pid = int((p / "worker.pid").read_text())
            require(not stopped(pid), "provider died early")
            if op == "stop":
                command(run, "Stop")
                notice(run, "exit null")
            elif op == "reload":
                expect(run, "plugin-reload demo", "Loaded demo")
            elif op == "unload":
                expect(run, "plugin-unload demo", "Unloaded demo")
                expect(run, "plugin-load demo.lua", "Loaded demo")
            else:
                end(run)
            until(lambda: stopped(pid))


def responsiveness(exe, vm, root):
    path = delayed(root)
    with listen(exe, vm, root, JOB, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        command(run, "Go")
        notice(run, "ready")
        send(run, "iX<Esc>")
        wait(run, lambda s: "Xdocument" in s[0] and "[+]" in s[-2])
        send(run, "u")
        wait(run, lambda s: "document" in s[0] and "[+]" not in s[-2])
        (root / "project/release").touch()
        notice(run, "exit 0")
        end(run)


def streams(exe, vm, root):
    path = tool(
        root,
        """import os,sys
assert not os.getenv("UNRELATED_TOKEN")
assert os.read(0,1)==b""
os.write(2,b"warn\\n")
os.write(1,b"a\\r\\nb\\nlast")
sys.exit(6)
""",
    )
    body = (
        """local a,b="",""
local status="pending"
"""
        + cmd(
            "Go",
            """local h=ctx.process.stream({command="provider"},function(c,e)
 assert(e.plugin_name=="demo")
 if e.type=="stdout" then a=a..e.line.."/"
 elseif e.type=="stderr" then b=b..e.line.."/"
 elseif e.type=="exit" then status=a..b..e.code end
end)
ctx.ui.message("started")""",
        )
        + cmd("Report", "ctx.ui.message(status)")
    )
    with listen(exe, vm, root, body, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        expect(run, "Go", "started")
        require(reported(run) == "a/b/last/warn/6", "stream or exit order")
        end(run)


def burst(exe, vm, root):
    path = tool(
        root,
        """import sys
sys.stdout.write("x"*262145+"\\n")
for i in range(200): print(i)
""",
    )
    body = (
        """local status="pending"
local count=0
local errors=0
"""
        + cmd(
            "Go",
            """ctx.process.stream({command="provider"},function(c,e)
 if e.type=="stdout" then assert(tonumber(e.line)==count);count=count+1
 elseif e.type=="error" then errors=errors+1
 elseif e.type=="exit" then status=count.."/"..errors.."/"..e.code end
end)
ctx.ui.message("started")""",
        )
        + cmd("Report", "ctx.ui.message(status)")
    )
    with listen(exe, vm, root, body, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        expect(run, "Go", "started")
        require(reported(run) == "200/1/0", "missing or reordered line after overflow")
        end(run)


def bad_grants(exe, vm, root):
    alias = "demo/tool=/usr/bin/true"
    for opts in [
        [PROCESS, alias],
        [FILES, "demo/Read"],
        ["--plugin-host", str(vm), PROCESS, "a/b=relative"],
        ["--plugin-host", str(vm), "--process-arg", "bad"],
        ["--plugin-host", str(vm), PROCESS, alias, PROCESS, alias],
        ["--plugin-host", str(vm), FILES, "demo/Read", FILES, "demo/Read"],
    ]:
        r = subprocess.run(
            [exe, *opts, "--check-config"],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=5,
        )
        require(r.returncode > 0 and r.stderr, "invalid grant accepted")


def cancel_search(exe, vm, root):
    # Force many incremental scan steps. Only the in-flight read is
    # cancelled. A later request to the same generation must still work.
    data = b"x" * 400000
    for i in range(80):
        (root / "project" / f"input-{i}").write_bytes(data)
    body = cmd(
        "Find",
        """local data,err=ctx.workspace.search_content{pattern="none",regex=false}
ctx.ui.message(err and "failed "..err.message or "finished")""",
    )
    body += cmd(
        "Again",
        """local dir=ctx.workspace.list_directory(".")
ctx.ui.message("entries "..#dir.entries)""",
    )
    with listen(exe, vm, root, body, FILES, "demo/Find", FILES, "demo/Again") as run:
        ready(run)
        command(run, "Find")
        notice(run, SEARCHING)
        keys(run, ["Escape"])
        notice(run, "failed Search cancelled")
        expect(run, "Again", "entries 81")
        end(run)


def same_name(exe, vm, root):
    # A replacement can reuse the command name. It must not inherit an
    # already running tool or live callbacks from its previous generation.
    path = delayed(root)
    with listen(exe, vm, root, JOB, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        command(run, "Go")
        notice(run, "ready")
        pid = int((root / "project/worker.pid").read_text())
        (root / "demo.lua").write_text("not valid syntax =")
        expect(run, "plugin-reload demo", "Plugin load failed")
        require(not stopped(pid), "failed reload discarded the previous child")
        (root / "project/release").touch()
        notice(run, "exit 0")
        until(lambda: stopped(pid))
        end(run)


def search_payload(exe, vm, root):
    (root / "project/src").mkdir()
    (root / "project/src/main.txt").write_text("start\n雪 snow SNOW\r\n")
    body = cmd(
        "Search",
        """local x=ctx.workspace.search_content{pattern="snow",regex=false,generation=5}
local v=x.items[1]
local loc=v.data.location
assert(x.total==1 and not x.truncated and x.preview_enabled and x.generation==5 and x.error=="")
assert(v.kind=="FileMatch" and v.detail=="雪 snow SNOW")
assert(v.label=="main.txt" and v.annotation=="src/:2:5")
assert(loc.line==1 and loc.column==4 and loc.column_encoding=="utf8-byte")
assert(loc.path==x.root.."/src/main.txt" and v.id==loc.path..":1:4")
assert(red.util.equal(v.preview,v.data.preview))
assert(red.util.equal(v.preview.matches,{{4,8},{9,13}}))
assert(red.util.equal(v.detail_matches,{{2,6},{7,11}}))
ctx.ui.message("verified")""",
    )
    with listen(exe, vm, root, body, FILES, "demo/Search") as run:
        ready(run)
        expect(run, "Search", "verified")
        end(run)


def descendant(exe, vm, root):
    # The leader closes both streams, leaving a child in the original
    # process group. Wait for the child to announce itself before exit.
    path = tool(
        root,
        """import os,sys,time
from pathlib import Path
if os.fork()==0:
    os.close(1)
    os.close(2)
    Path("child").write_text(str(os.getpid()))
    time.sleep(1)
    Path("late").touch()
    os._exit(0)
while not Path("child").exists(): time.sleep(.005)
""",
    )
    with listen(exe, vm, root, JOB, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        command(run, "Go")
        notice(run, "exit 0")
        pid = int((root / "project/child").read_text())
        expect(run, "plugin-unload demo", "Unloaded demo")
        end(run)
    until(lambda: stopped(pid))
    require(not (root / "project/late").exists(), "provider outlived its process group")


def raw_limit(exe, vm, root):
    path = tool(
        root,
        r"""import sys
sys.stdout.write("x"*3145728+"\nafter\n")
""",
    )
    body = (
        """local result="pending"
local log=""
"""
        + cmd(
            "Go",
            """ctx.process.stream({command="provider"},function(_,e)
 if e.type=="stdout" then log=log..e.line
 elseif e.type=="error" then log=log..(e.message=="Process output limit exceeded" and "cap/" or "line/")
 elseif e.type=="exit" then result=log..red.json.encode(e.code) end
end)
ctx.ui.message("started")""",
        )
        + cmd("Report", "ctx.ui.message(result)")
    )
    with listen(exe, vm, root, body, PROCESS, "demo/provider=" + str(path)) as run:
        ready(run)
        expect(run, "Go", "started")
        value = reported(run)
        require(value == "line/cap/null", "incorrect raw budget " + value)
        end(run)


CHECKS = [
    templates,
    workspace,
    denied,
    denied_read,
    private_files,
    timers,
    lifecycle,
    responsiveness,
    streams,
    burst,
    bad_grants,
    cancel_search,
    same_name,
    search_payload,
    descendant,
    raw_limit,
]


def check(fn, exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "project").mkdir()
        doc = root / "project/doc.md"
        doc.write_text(DOC)
        fn(exe, vm, root)
        require(doc.read_text() == DOC, "file changed on disk")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    check_templates()
    report = {}
    for mode in host.MODES:
        names = []
        for fn in CHECKS:
            check(fn, host.program(mode), host.worker(mode))
            names.append(fn.__name__)
        print(mode, len(names), "service integration checks passed", flush=True)
        report[mode] = names
    verify(info)
    (WORK / "live.json").write_text(json.dumps(report, indent=2) + "\n")
