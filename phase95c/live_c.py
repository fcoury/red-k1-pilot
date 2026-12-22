"""Real terminal checks around local packages, module lifetimes and persistence."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_c import (
    ROOT,
    WORK,
    host,
    require,
    write_package,
    launch,
    start,
    expect,
    send,
    invoke,
    end,
    wait,
    verify,
    fixed,
)
from reference_c import red, environment
from cases_c import manifest

PRELUDE = 'local red=require("red")\n'


def cmd(name, body):
    return 'red.command{name="' + name + '",run=function(ctx) ' + body + " end}\n"


def pkg(root, owner, body, extra="", entry="src/main.lua", modules=None):
    files = {
        "red-plugin.toml": manifest(owner, entry) + extra,
        entry: PRELUDE + body if entry.endswith(".lua") else body,
    }
    write_package(root, {**files, **(modules or {})})


def inputs(worker, *extra):
    return ["--plugin-host", str(worker), *extra, "doc.md"]


def discovery(exe, worker, root):
    folder = root / "plugins"
    folder.mkdir()
    for path, owner, command in [
        ("a-folder", "first", "Alpha"),
        ("z-folder", "last", "Zulu"),
        (".hidden", "hidden", "Hidden"),
    ]:
        pkg(folder / path, owner, cmd(command, 'ctx.ui.message("' + owner + '")'))
    pkg(folder / "b-other", "clash", cmd("Alpha", 'ctx.ui.message("wrong")'))
    pkg(folder / "c-broken", "bad", "-- invalid\nlocal =")
    pkg(root / "external", "elsewhere", cmd("Outside", 'ctx.ui.message("wrong")'))
    (folder / "link").symlink_to(root / "external")
    with launch(exe, root, inputs(worker, "--plugin-dir", "plugins")) as run:
        start(run)
        wait(run, lambda r: "Loaded last" in r[-1])
        expect(run, "plugins", "first/Alpha last/Zulu")
        expect(run, "Alpha", "first")
        expect(run, "Zulu", "last")
        end(run)
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugins", "No plugin commands")
        end(run)


def generated(exe, worker, root):
    subprocess.run(
        [red("release"), "plugin", "new", "demo", "--template", "command"],
        cwd=root,
        env=environment(root),
        capture_output=True,
        timeout=8,
        check=True,
    )
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugin-load demo/red-plugin.toml", "Loaded demo")
        expect(run, "Demo name=K1", "Hello, K1")
        end(run)


def husk(exe, worker, root):
    pkg(
        root / "fixture",
        "husk",
        r"""#[red::command(name="HuskMessage")]
fn show(){red::execute("Print","Husk package");}""",
        entry="source/hello.hk",
    )
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugin-load fixture", "Loaded husk")
        expect(run, "HuskMessage", "Husk package")
        end(run)


def frozen_modules(exe, worker, root):
    folder = root / "directory"
    body = """local value = require("stuff.value")
red.command{name="Count",agent=true,result="integer",run=function()return value end}
""" + cmd("Local", "ctx.ui.message(tostring(value))")
    pkg(folder, "counter", body, modules={"stuff/value.lua": "return 7"})
    with launch(exe, root, inputs(worker, "--grant", "counter/Count")) as run:
        start(run)
        expect(run, "plugin-load directory", "Loaded counter")
        (folder / "stuff/value.lua").write_text("return 12")
        expect(run, "Local", "7")
        expect(run, "agent counter/Count", "Result: 7")
        expect(run, "plugin-reload counter", "Loaded counter")
        expect(run, "agent counter/Count", "Result: 12")
        (folder / "stuff/value.lua").write_text("local =")
        expect(run, "plugin-reload counter", "Plugin load failed")
        expect(run, "Local", "12")
        expect(run, "agent counter/Count", "Result: 12")
        end(run)


def reload_state(exe, worker, root):
    folder = root / "pkg"
    body = """local n=0
red.lifecycle("activate",function(ctx) n=10 end)
red.lifecycle("state_export",function() return {number=n} end)
red.lifecycle("state_import",function(_,s) n=s.number end)
red.command{name="Next",run=function(ctx)n=n+1;ctx.ui.message(tostring(n))end}
"""
    pkg(folder, "stable", body)
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugin-load pkg", "Loaded stable")
        expect(run, "Next", "11")
        pkg(
            folder,
            "stable",
            body.replace("n=s.number", 'error("rejected")').replace(
                "n=10", 'ctx.ui.message("leaked")'
            ),
        )
        expect(run, "plugin-reload stable", "Plugin load failed")
        expect(run, "plugin-log", "11")
        expect(run, "Next", "12")
        pkg(folder, "stable", body)
        expect(run, "plugin-reload stable", "Loaded stable")
        expect(run, "Next", "13")
        pkg(folder, "different", body)
        expect(run, "plugin-reload stable", "Plugin load failed")
        expect(run, "Next", "14")
        expect(run, "plugin-unload stable", "Unloaded stable")
        expect(run, "plugins", "No plugin commands")
        end(run)


def grants(exe, worker, root):
    source = cmd(
        "Inspect",
        """local data,e=ctx.documents.snapshot()
ctx.ui.message(data and data.document.text:sub(1,3) or e.message)""",
    )
    pkg(root / "folder", "identity", source)
    for grant, expected in [
        ("folder/Inspect", "Document access denied"),
        ("identity/Inspect", "doc"),
    ]:
        with launch(exe, root, inputs(worker, "--grant-documents", grant)) as run:
            start(run)
            expect(run, "plugin-load folder", "Loaded identity")
            expect(run, "Inspect", expected)
            end(run)


def storage(exe, worker, root, persist):
    for name in ("One", "Two"):
        body = cmd(
            name,
            """local n=ctx.storage.get("count")
if n==red.json.null then n=0 end
local _,e=ctx.storage.set("count",n+1)
ctx.ui.message(e and e.message or tostring(n+1))""",
        )
        pkg(root / name, name.lower(), body)
    state = root / "store.json"
    args = ["--plugin-state", state.name] if persist else []
    for session in range(2):
        with launch(exe, root, inputs(worker, *args)) as run:
            start(run)
            expect(run, "plugin-load One", "Loaded one")
            expect(run, "plugin-load Two", "Loaded two")
            base = 2 if persist and session else 0
            expect(run, "One", str(base + 1))
            expect(run, "Two", str(2 if persist and session else 1))
            expect(run, "plugin-unload one", "Unloaded one")
            expect(run, "plugin-load One", "Loaded one")
            expect(run, "One", str(base + 2))
            end(run)
    require(state.exists() == persist, "storage opt-in")
    if persist:
        require(state.stat().st_mode & 0o077 == 0, "state is accessible to another user")
        data = json.loads(state.read_bytes())
        require(
            data == dict(red_plugin_state=1, owners={"one": {"count": 4}, "two": {"count": 2}}),
            "unexpected persisted state",
        )


def conflict(exe, worker, root):
    pkg(
        root / "plugin",
        "store",
        cmd(
            "Write",
            """local _,e=ctx.storage.set("key","x")
ctx.ui.message(e and e.message or "ok")""",
        ),
    )
    state = root / "state.json"
    with launch(exe, root, inputs(worker, "--plugin-state", state.name)) as run:
        start(run)
        expect(run, "plugin-load plugin", "Loaded store")
        expect(run, "Write", "ok")
        state.write_text("changed")
        expect(run, "Write", "Plugin state changed on disk")
        end(run)
    require(state.read_text() == "changed", "overwrote changed data")


def safety(exe, worker, root):
    state = root / "state.json"
    for data in [
        b"{}",
        b'{"red_plugin_state":1,"owners":{},"owners":{}}',
        b'{"red_plugin_state":2,"owners":{}}',
        b"not-json",
    ]:
        state.write_bytes(data)
        state.chmod(0o600)
        p = subprocess.run(
            [exe, *inputs(worker, "--plugin-state", state.name)],
            cwd=root,
            env=environment(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
        )
        require(
            p.returncode > 0 and b"plugin state" in p.stderr.lower() and state.read_bytes() == data,
            "invalid state accepted",
        )
    (root / "outside.lua").write_text("return 1")
    pkg(
        root / "linked",
        "linked",
        'local n=require("external")\n' + cmd("Run", "ctx.ui.message(tostring(n))"),
    )
    (root / "linked/external.lua").symlink_to(root / "outside.lua")
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugin-load linked", "Plugin load failed")
        expect(run, "plugins", "No plugin commands")
        end(run)


def loose(exe, worker, root):
    (root / "loose.lua").write_text(
        PRELUDE + 'local x=require("value")\n' + cmd("Show", "ctx.ui.message(x)")
    )
    (root / "loose").mkdir()
    (root / "loose/value.lua").write_text('return "adjacent"')
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugin-load loose.lua", "Loaded loose")
        expect(run, "Show", "adjacent")
        end(run)


def lazy(exe, worker, root):
    folder = root / "local"
    folder.mkdir()
    pkg(
        folder / "package",
        "lazy",
        """local value="old"
red.lifecycle("activate",function(ctx) value="activated";ctx.ui.message("activation") end)
""" + cmd("Wake", "ctx.ui.message(value)"),
        extra='[activation]\ncommands=["Wake"]\n',
    )
    with launch(exe, root, inputs(worker, "--plugin-dir", "local")) as run:
        start(run)
        wait(run, lambda r: "Loaded lazy" in r[-1])
        expect(run, "plugin-log", "No plugin messages")
        expect(run, "Wake", "activation | activated")
        expect(run, "Wake", "activated")
        end(run)


def session_only(exe, worker, root):
    storage(exe, worker, root, False)


def event_triggers(exe, worker, root):
    plugins = root / "local"
    plugins.mkdir()
    for name, event, listen in [
        ("Ready", "editor:ready", False),
        ("Moved", "cursor:moved", False),
        ("Prefix", "onEvent:cursor:moved", False),
        ("Listener", "cursor:moved", True),
    ]:
        body = """local s="S"
red.lifecycle("activate",function()s=s.."A"end)
"""
        if listen:
            body += 'red.on("cursor:moved",function()s=s.."M"end)\n'
        pkg(
            plugins / name,
            name.lower(),
            body + cmd(name, "ctx.ui.message(s)"),
            extra=f'[activation]\nevents=["{event}"]\n',
        )
    with launch(exe, root, inputs(worker, "--plugin-dir", "local")) as run:
        start(run)
        wait(run, lambda r: "Loaded ready" in r[-1])
        expect(run, "Ready", "SA")
        expect(run, "plugin Moved", "Unknown plugin command")
        send(run, "l")
        wait(run, lambda r: "1:2" in r[-2])
        for name in ["Moved", "Prefix", "Listener"]:
            expect(run, name, "SAM" if name == "Listener" else "SA")
        end(run)


def reload_before_activation(exe, worker, root):
    plugins = root / "local"
    plugins.mkdir()
    for owner in ("Plain", "State"):
        body = """local s="S"
red.lifecycle("activate",function()s=s.."A"end)
red.lifecycle("state_import",function(_,v)s=s.."I"..type(v) end)
"""
        if owner == "State":
            body += 'red.lifecycle("state_export",function()return nil end)\n'
        pkg(
            plugins / owner,
            owner.lower(),
            body + cmd(owner, "ctx.ui.message(s)"),
            extra='[activation]\nevents=["cursor:moved"]\n',
        )
    with launch(exe, root, inputs(worker, "--plugin-dir", "local")) as run:
        start(run)
        wait(run, lambda r: "Loaded state" in r[-1])
        for command in ["Plain", "State"]:
            expect(run, "plugin " + command, "Unknown plugin command")
            expect(run, "plugin-reload " + command.lower(), "Loaded " + command.lower())
            expect(run, command, "SA")
        expect(run, "plugin-reload state", "Loaded state")
        expect(run, "State", "SAIuserdata")
        end(run)


def prepare_before_export(exe, worker, root):
    folder = root / "pkg"
    source = """local n=0
red.lifecycle("state_export",function()n=n+1;return n end)
red.lifecycle("state_import",function(_,v)n=v end)
""" + cmd("Count", "ctx.ui.message(tostring(n))")
    pkg(folder, "stable", source)
    with launch(exe, root, inputs(worker)) as run:
        start(run)
        expect(run, "plugin-load pkg", "Loaded stable")
        for body, extra in [
            ("local =", ""),
            ('require("missing")\n' + source, ""),
            (source, '[activation]\ncommands=["Absent"]\n'),
        ]:
            pkg(folder, "stable", body, extra=extra)
            expect(run, "plugin-reload stable", "Plugin load failed")
            expect(run, "Count", "0")
        pkg(folder, "stable", source)
        expect(run, "plugin-reload stable", "Loaded stable")
        expect(run, "Count", "1")
        end(run)


def restart(exe, worker, root):
    storage(exe, worker, root, True)


def exit_after_save(exe, worker, root):
    probe = root / "probe"
    probe.write_text(
        f"#!{sys.executable} -B\n" + Path(__file__).with_name("exit_probe.py").read_text()
    )
    probe.chmod(0o700)
    (root / "finish.lua").write_text("-- fixture")
    (root / "save.txt").write_text("initial\n")
    with launch(exe, root, ["--plugin-host", str(probe), "save.txt"]) as run:
        start(run)
        expect(run, "plugin-load finish.lua", "Loaded finish")
        send(run, "iZ<Esc>")
        wait(run, lambda r: "Zinitial" in r[0])
        end(run, "wq")
    require((root / "save.txt").read_bytes() == b"Zinitial\n", "missing saved bytes")
    records = list(map(json.loads, (root / "trace.jsonl").read_text().splitlines()))
    require(
        records == [[1, "load", None], [2, "event", "file:saved"], [3, "exit", None]],
        f"shutdown order {records}",
    )


def example(exe, worker, root):
    import shutil

    shutil.copytree(ROOT / "examples/packages/visits", root / "pkg")
    for profile in ("debug", "release"):
        result = subprocess.run(
            [red(profile), "plugin", "try", "pkg", "Visit", "--json"],
            cwd=root,
            env=environment(root),
            check=True,
            capture_output=True,
            timeout=10,
        )
        require(
            json.loads(result.stdout)["data"]["result"] == "1 this session | 1 total | red.json",
            "original example",
        )
    args = inputs(worker, "--plugin", "pkg", "--plugin-state", "visits.json")
    with launch(exe, root, args) as run:
        start(run)
        wait(run, lambda r: "Loaded visits" in r[-1])
        expect(run, "Visit", "1 this session | 1 total | red.json")
        expect(run, "plugin-reload visits", "Loaded visits")
        expect(run, "Visit", "2 this session | 2 total | red.json")
        end(run)
    with launch(exe, root, args) as run:
        start(run)
        wait(run, lambda r: "Loaded visits" in r[-1])
        expect(run, "Visits", "0 this session | 2 total | red.json")
        end(run)


CHECKS = (
    example,
    generated,
    husk,
    loose,
    frozen_modules,
    reload_state,
    grants,
    discovery,
    lazy,
    event_triggers,
    reload_before_activation,
    prepare_before_export,
    exit_after_save,
    session_only,
    restart,
    conflict,
    safety,
)


def check(fn, exe, worker):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "doc.md").write_text("doc\n")
        fn(exe, worker, root)
        require((root / "doc.md").read_text() == "doc\n", "modified document")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in host.MODES:
        reports = []
        for fn in CHECKS:
            check(fn, host.program(mode), host.worker(mode))
            reports.append(fn.__name__)
        print(mode, len(reports), "integration checks passed", flush=True)
        results[mode] = reports
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
