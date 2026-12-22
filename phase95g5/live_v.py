"""Exercise viewport boundaries, hostile replies and visible teardown over a real terminal."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import sys
import tempfile
import time

from reference_v import (
    HERE,
    ROOT,
    WORK,
    PLUGIN,
    fixed,
    prepare,
    launch,
    start,
    wait,
    command,
    send,
    keys,
    rows,
    end,
)
from cases_v import DOC, case
from verify_v import host, require, verify
from verify_g import expect, showing, dismissed
from reference_r import private, snapshot
from cases_r import case as saved_case

OBSERVER = """local r=require("red")
local result="none"
local function read(ctx)
 local v=ctx.snapshot.viewport()
 if not v then result="blind";return end
 assert(not v.file and not ctx.snapshot.windows() and #v.rows==22)
 assert(v.rows[22].line==21 and not v.rows[23])
 result=v.rows[1].text
end
r.on("editor:ready",read)
r.on("buffer:changed",read)
r.command{name="COMMAND",run=function(ctx)
 assert(not ctx.snapshot.viewport())
 ctx.ui.message(result)
end}
"""
INVALID = ["forged", "control", "extra", "negative", "count", "bytes", "color", "glyph"]
DELAYED = ["switch", "return", "edit", "unload"]
PEERS = [*INVALID, *DELAYED, "valid", "nonspace", "dead"]
ALL = [
    "denied",
    "isolation",
    "reload",
    "resize",
    "split",
    "restore",
    "theme",
    "refresh",
    "preview",
    *PEERS,
]


def count(screen):
    return sum(line.count("│") for line in screen[:-2])


def bars(run, n):
    wait(run, lambda s: count(s) == n)


def peer(exe, root, name, flags):
    worker = root / "peer"
    worker.write_text(f"#!{sys.executable} -ISB\n" + (HERE / "probe_v.py").read_text())
    worker.chmod(0o700)
    (root / "scenario").write_text(name)
    flags[1] = str(worker)
    if name == "forged":
        del flags[2:4]
    with launch(exe, root, flags) as run:
        start(run)
        if name in DELAYED:
            wait(run, lambda s: (root / "waiting").exists())
            if name in ("switch", "return"):
                command(run, "bn")
                wait(run, lambda s: "b.txt" in s[-2])
                if name == "return":
                    command(run, "bp")
                    wait(run, lambda s: "a.txt" in s[-2])
            elif name == "edit":
                send(run, "ix<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
            else:
                expect(run, "plugin-unload indent_guides", "Unloaded indent_guides")
            (root / "release").touch()
        if name != "unload":
            message = "Failed: indent_guides" if name in INVALID else "finished"
            wait(run, lambda s: message in s[-1])
        time.sleep(0.08)
        require(count(rows(run)) == int(name in ("dead", "valid")), name + " guide count")
        if name == "dead":
            (root / "release").touch()
            bars(run, 0)
        end(run)


def isolation(exe, vm, root):
    flags = ["--plugin-host", str(vm), "--grant-viewport", "draw"]
    for name in ("draw", "blind"):
        (root / (name + ".lua")).write_text(OBSERVER.replace("COMMAND", name.title()))
        flags += ["--plugin", name + ".lua"]
    with launch(exe, root, flags + ["a.txt"]) as run:
        start(run)
        wait(run, lambda s: "Loaded blind" in s[-1])
        for value in ("alpha", "freshalpha"):
            if value != "alpha":
                send(run, "ifresh<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
            expect(run, "Draw", value)
            expect(run, "Blind", "blind")
        end(run)


def themes(run):
    def palette(rgb):
        wait(run, lambda s: "│" in s[1] and f"38;2;{rgb}m│" in rows(run, True)[1])

    dark = "28;28;34"
    light = "236;232;233"
    palette(dark)
    for key in ("Escape", "Enter"):
        command(run, "ThemeBrowser")
        wait(run, lambda s: showing(s, "Themes"))
        keys(run, ["Down"])
        wait(run, lambda s: any("›" in r and "red-light" in r for r in s))
        palette(light)
        keys(run, [key])
        dismissed(run)
        palette(dark if key == "Escape" else light)


def exercise(exe, vm, root, name):
    if name == "preview":
        demo = runpy.run_path(str(ROOT / "examples/guides/preview.py"))
        demo["prepare"](root)
        with launch(exe, root, demo["command"](exe, vm)[1:]) as run:
            start(run)
            wait(run, lambda s: "Loaded theme_browser" in s[-1] and count(s) > 0)
            send(run, "5j")
            wait(run, lambda s: "6:1" in s[-2] and count(s) > 0)
            end(run)
        return
    c = case(name, text=DOC * 5 if name == "isolation" else DOC)
    _, args = prepare(root, c, vm)
    if name in PEERS:
        peer(exe, root, name, args + list(c["files"]))
    elif name == "isolation":
        isolation(exe, vm, root)
    else:
        paths = list(c["files"])
        if name == "denied":
            del args[2:4]
        if name == "theme":
            (root / "colors.lua").write_bytes((PLUGIN.parent / "theme_browser.lua").read_bytes())
            args += ["--plugin", "colors.lua"]
        if name == "restore":
            (root / "trial.lua").write_bytes((PLUGIN.parent / "session_restore.lua").read_bytes())
            private(root, snapshot(root, saved_case("restored")), "trial")
            args += [
                "--plugin-state",
                "store.json",
                "--grant-restore",
                "trial",
                "--plugin",
                "trial.lua",
            ]
            paths = []
        with launch(exe, root, args + paths) as run:
            start(run)
            if name == "denied":
                wait(run, lambda s: "Plugin load failed" in s[-1])
                bars(run, 0)
            elif name == "restore":
                wait(run, lambda s: "b.txt" in s[-2] and "2:3" in s[-2] and count(s) == 1)
            else:
                bars(run, 7)
                if name == "reload":
                    source = root / PLUGIN.name
                    source.write_text("invalid Lua =")
                    expect(run, "plugin-reload indent_guides", "Plugin load failed")
                    bars(run, 7)
                    send(run, "j")
                    wait(run, lambda s: "2:1" in s[-2] and count(s) == 7)
                    source.write_bytes(PLUGIN.read_bytes())
                    expect(run, "plugin-reload indent_guides", "Loaded indent_guides")
                    bars(run, 7)
                    expect(run, "plugin-unload indent_guides", "Unloaded indent_guides")
                    bars(run, 0)
                    expect(run, "plugin-load " + PLUGIN.name, "Plugin load failed")
                if name == "theme":
                    themes(run)
                if name == "resize":
                    run("resize-window", "-t", "pilot", "-x", "65", "-y", "18")
                    wait(run, lambda s: len(s) == 18 and count(s) == 7)
                if name == "split":
                    command(run, "split")
                    wait(run, lambda s: sum("first" in line for line in s) == 2 and count(s) == 7)
                if name == "refresh":
                    command(run, "e!")
                    time.sleep(0.12)
                    bars(run, 7)
                    expect(run, "w c.txt", "Written")
                    bars(run, 7)
                    p = root / "c.txt"
                    require(p.read_text() == DOC, "renamed bytes")
                    p.write_text("head\n    one\n")
                    command(run, "e!")
                    wait(run, lambda s: "one" in s[1] and count(s) == 1)
            end(run)
    for filename, text in c["files"].items():
        require((root / filename).read_bytes() == text.encode(), name + " changed file")


def check(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        exercise(exe, vm, Path(d), name)
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(
                pool.map(lambda n: check(host.program(mode), host.worker(mode), n), ALL)
            )
        print(mode, len(ALL), "viewport and lifecycle probes passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
