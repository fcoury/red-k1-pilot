"""Real terminal checks for layout, grant boundaries, worker faults and inlay ranges."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_bar import (
    ROOT,
    WORK,
    HERE,
    PLUGIN,
    launch,
    install,
    start,
    end,
    wait,
    rows,
    command,
    send,
    keys,
    opened,
    bar_style,
)
from cases_bar import case, BODY
from verify_bar import host, require, verify, fixed
from terminal import environment
from verify_g import expect

BASIC = case("probe", other="docs/sample.md")
BAD = [
    "window",
    "document",
    "marker",
    "bar-action",
    "duplicate",
    "many",
    "huge",
    "color",
    "big-rgb",
    "negative",
    "folder-id",
    "bad-separator",
    "symbol",
    "role",
    "control",
    "bidi",
    "blank-label",
    "empty-id",
    "missing",
    "id",
    "stray",
    "dead",
    "departed",
]
RELAY = [
    *BAD,
    "retire",
    "visibility",
    "activation",
    "delayed",
    "delay-switch",
    "late-reload",
    "hold-motion",
]
SCOPED = [
    "no-grant",
    "wrong",
    "inlay",
    "progress",
    "viewport",
    "permissions",
    "bad-toml",
    "late",
    "outside",
    "nested-root",
    "no-command",
    "multi",
    "inlay-first",
    "bar-first",
]
ORDINARY = [
    "unload",
    "reload",
    "failed-reload",
    "rename",
    "scratch",
    "dirty",
    "motion",
    "narrow",
    "blank",
    "replace",
    "recall",
    "no-symbols",
    "disabled",
    "timer-unload",
    "preview",
]


def trail(run, label="model.rs"):
    return wait(run, lambda s: label in s[0] and bool(s[1].strip()))


def full(run):
    return wait(run, lambda s: "item_01" in s[0] and "item_22" in s[21])


@contextmanager
def fixture(exe, vm, c=BASIC):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, c, vm)
        with launch(exe, root, [*args, *c["files"]], settings=cfg) as run:
            start(run)
            yield root, run
            end(run)
        for path, body in c["files"].items():
            require((root / path).read_bytes() == body.encode(), "implicit write")


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        gate = Path(d)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_bar.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))
        with fixture(exe, peer) as (root, run):
            if name in BAD:
                wait(run, lambda s: "failed" in s[-1].lower())
                full(run)
                require("barbecue" not in rows(run)[0], "invalid bar")
                send(run, "j")
                wait(run, lambda s: s[-2].endswith(" 2:1"))
                return
            if name == "visibility":
                trail(run)
                send(run, "j")
                wait(run, lambda s: "cursor:moved" in (gate / "trace").read_text())
                packets = [json.loads(s) for s in (gate / "trace").read_text().splitlines()]
                for msg in packets:
                    snap = msg.get("breadcrumbs")
                    if snap is None:
                        continue
                    data = snap["window"]
                    require(
                        set(data)
                        == {
                            "window_id",
                            "buffer_index",
                            "document_id",
                            "revision",
                            "breadcrumb_components",
                            "cursor",
                        },
                        "extra snapshot",
                    )
                    require(
                        data["breadcrumb_components"] == ["src", "view", "model.rs"]
                        and "item_01" not in str(snap)
                        and str(root) not in str(snap),
                        "snapshot disclosure",
                    )
                return
            if name == "hold-motion":
                trail(run)
                send(run, "j")
            wait(run, lambda s: (gate / "waiting").exists())
            if name == "retire":
                trail(run)
                (gate / "release").touch()
                full(run)
                return
            if name == "delayed":
                command(run, "e!")
                time.sleep(0.13)
            elif name == "late-reload":
                command(run, "plugin-unload barbecue")
                wait(run, lambda s: "Unloaded barbecue" in s[-1])
            else:
                command(run, "bn")
                wait(run, lambda s: "sample.md" in s[-2])
            (gate / "release").touch()
            if name == "late-reload":
                full(run)
            elif name == "delayed":
                trail(run)
            else:
                panel = trail(run, "sample.md")
                require(
                    "model.rs" not in panel[0] and "another file" in panel[1],
                    "stale window publication",
                )


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/breadcrumbs/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
            start(run)
            trail(run, "palette.rs")
            command(run, "bn")
            trail(run, "colors.md")
            command(run, "bn")
            wait(run, lambda s: s[0].startswith("…") and "night.json" in s[0])
            command(run, "bp")
            trail(run, "colors.md")
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            wait(run, lambda s: "Terminal colors" in s[0])
            end(run)
        require(
            all((root / k).read_text() == v for k, v in demo["FILES"].items()), "demo wrote files"
        )


def inlay(exe, vm, first):
    from reference_hints import request, respond
    from cases_hints import hint

    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, BASIC, vm)
        path = PLUGIN.parent / "inlay_hints.lua"
        (root / path.name).write_bytes(path.read_bytes())
        peer = root / "fixture"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g11/server.py").read_text())
        peer.chmod(0o700)
        hints = ["--plugin", path.name, "--grant-inlay-hints", "inlay_hints"]
        flags = hints + args if first else args + hints
        with launch(exe, root, [*flags, "--lsp", str(peer), *BASIC["files"]], settings=cfg) as run:
            start(run)
            trail(run)
            source = next(iter(BASIC["files"]))

            def extent(i):
                region = request(root, run, i, source)["params"]["range"]
                require(
                    region["start"] == dict(line=0, character=0)
                    and region["end"]["character"] == 0,
                    "range shape",
                )
                return region["end"]["line"]

            count = extent(0)
            i = 0
            if count == 22:
                i = 1
                count = extent(i)
            require(count == 21, "bar needs one row")
            respond(root, i, result=[hint("last", 20, 1)])
            wait(run, lambda s: "=> last" in s[21] and "model.rs" in s[0])
            if i:
                respond(root, result=[hint("stale", 0, 1)])
                time.sleep(0.15)
                require("stale" not in str(rows(run)), "old view took effect")
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            require(extent(i + 1) == 22, "missing returned row")
            respond(root, i + 1, result=[hint("expanded", 21, 1)])
            wait(run, lambda s: "=> expanded" in s[21] and "item_01" in s[0])
            end(run)


def scoped(exe, vm, name):
    if name in ("inlay-first", "bar-first"):
        return inlay(exe, vm, name == "inlay-first")
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, BASIC, vm)
        files = list(BASIC["files"])
        if name == "permissions":
            for flags in [
                args[2:],
                args[:2] + args[4:],
                args + args[4:],
                args + args[2:],
                args[:4] + ["--grant-breadcrumbs", "../bad"],
                args + ["--grant-inlay-hints", "barbecue"],
                args + ["--grant-viewport", "barbecue"],
                args + ["--grant-progress", "barbecue"],
            ]:
                p = subprocess.run(
                    [exe, *flags],
                    cwd=d,
                    env=environment(root),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=8,
                )
                require(
                    p.returncode != 0 and b"Red K1:" in p.stderr + p.stdout,
                    "invalid grant accepted",
                )
            return
        if name == "bad-toml":
            (root / "red").mkdir()
            for option in (
                "enabled=1",
                "show_file=false\nshow_file=false",
                'separator="\\u001b"',
                "truncate_marker=77",
                'separator="' + "x" * 4097 + '"',
            ):
                (root / "red/config.toml").write_text("[plugin_config.barbecue]\n" + option)
                check = subprocess.run(
                    [exe, *args, "--check-config"],
                    cwd=d,
                    env=environment(root),
                    capture_output=True,
                    timeout=6,
                )
                require(check.returncode != 0, "invalid setting accepted")
            return
        if name in ("no-grant", "late"):
            args = args[:4]
        if name == "late":
            args = args[:2]
        if name == "wrong":
            (root / "other.lua").write_text(
                "local r=require('red') r.on('editor:ready',function() end)"
            )
            args[5] = "other"
            args += ["--plugin", "other.lua"]
        if name in ("inlay", "progress", "viewport"):
            args[4] = "--grant-" + ("inlay-hints" if name == "inlay" else name)
        if name in ("outside", "nested-root"):
            args += ["--root", "src"]
            if name == "outside":
                files.reverse()
        if name == "multi":
            for plugin, grant in [("indent_guides", "viewport"), ("fidget", "progress")]:
                filename = plugin + ".lua"
                (root / filename).write_bytes((PLUGIN.parent / filename).read_bytes())
                args = ["--plugin", filename, "--grant-" + grant, plugin, *args]
            (root / files[0]).write_text("fn start() {\n    let x = 1;\n}\n")
        if name == "no-command":
            (root / PLUGIN.name).write_text("""local r=require('red')
r.command{name="Probe",run=function(ctx)
local _,w=ctx.editor.windows()
local _,d=ctx.documents.snapshot()
local _,s=ctx.editor.open_location{path="file",line=0,column=0}
ctx.ui.message(w and d and s and not ctx.snapshot.viewport() and "denied" or "leaked")
end}""")
        with launch(exe, root, args + files, settings=cfg) as run:
            start(run)
            if name == "late":
                expect(run, "plugin-load barbecue.lua", "Plugin load failed")
            elif name in ("no-grant", "progress", "inlay", "viewport"):
                wait(run, lambda s: "Plugin load failed" in s[-1])
                full(run)
            elif name == "no-command":
                wait(run, lambda s: "Loaded barbecue" in s[-1])
                expect(run, "Probe", "denied")
                full(run)
            elif name == "wrong":
                wait(run, lambda s: "Loaded other" in s[-1])
                full(run)
            elif name == "multi":
                wait(run, lambda s: "model.rs" in s[0] and "│" in s[2])
                expect(run, "plugin-unload barbecue", "Unloaded barbecue")
                wait(run, lambda s: "│" in s[1] and "fn start" in s[0])
            else:
                label = "sample.md" if name == "outside" else "model.rs"
                top = trail(run, label)[0]
                require(
                    top == (" sample.md" if name == "outside" else "view   model.rs"),
                    "wrong path projection",
                )
            end(run)


def ordinary(exe, vm, name):
    if name == "preview":
        return preview(exe, vm)
    c = BASIC
    if name == "blank":
        c = case(name, options="show_directory=false\nshow_file=false")
    if name == "scratch":
        c = case(name, None)
    if name == "no-symbols":
        c = case(name, options="show_symbols=false")
    if name == "disabled":
        c = case(name, options="enabled=false")
    with opened(exe, c, vm) as (root, run):
        if name == "blank":
            wait(run, lambda s: not s[0] and "item_01" in s[1] and "item_21" in s[21])
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            full(run)
            return
        if name == "disabled":
            full(run)
            return
        if name == "scratch":
            trail(run, "[No Name]")
            send(run, "iHello<Esc>")
            expect(run, "w scratch.txt", "Written")
            trail(run, "scratch.txt")
            require((root / "scratch.txt").read_text().strip() == "Hello", "wrong bytes")
            return
        trail(run)
        if name == "unload":
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            full(run)
            expect(run, "plugin-load barbecue.lua", "Plugin load failed")
        elif name == "reload":
            for i in range(3):
                expect(run, "plugin-reload barbecue", "Loaded barbecue")
                trail(run)
                require("item_01" in rows(run)[1], "extra row")
        elif name == "failed-reload":
            (root / PLUGIN.name).write_text("bad lua =")
            expect(run, "plugin-reload barbecue", "Plugin load failed")
            trail(run)
            command(run, "bn")
            trail(run, "sample.md")
        elif name in ("rename", "no-symbols"):
            send(run, "iX<Esc>")
            expect(run, "w other.lua", "Written")
            trail(run, "other.lua")
            require((root / "other.lua").read_text() == "X" + BODY, "wrong bytes")
            require("model.rs" not in rows(run)[0], "stale old name")
        elif name == "dirty":
            send(run, "iXYZ<Esc>")
            wait(run, lambda s: "[+]" in s[-2] and "XYZlet" in s[1])
            time.sleep(0.22)
            trail(run)
            send(run, "u")
            wait(run, lambda s: "[+]" not in s[-2] and "XYZ" not in s[1])
        elif name == "motion":
            send(run, "31j")
            wait(run, lambda s: "32:1" in s[-2] and "item_35" in s[21] and "item_15" in s[1])
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            wait(run, lambda s: "32:1" in s[-2] and "item_" in s[0])
        elif name == "narrow":
            for width, height in [(48, 10), (110, 34), (52, 15)]:
                run("resize-window", "-t", "pilot", "-x", str(width), "-y", str(height))
                wait(
                    run,
                    lambda s: len(s) == height
                    and "model.rs" in s[0]
                    and f"item_{height-3:02d}" in s[height - 3],
                )
        elif name == "replace":
            (root / "other.txt").write_text("other\n")
            command(run, "e other.txt")
            trail(run, "other.txt")
            (root / "other.txt").write_text("new\n")
            command(run, "e!")
            wait(run, lambda s: "new" in s[1] and "other.txt" in s[0])
        elif name == "recall":
            for cmd, target in [("bn", "sample.md"), ("bp", "model.rs")] * 4:
                command(run, cmd)
                trail(run, target)
        elif name == "timer-unload":
            send(run, "iY<Esc>")
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            full(run)
            time.sleep(0.3)
            require("model.rs" not in rows(run)[0], "late timer")


ALL = [*RELAY, *SCOPED, *ORDINARY]


def check(exe, vm, name):
    try:
        if name in RELAY:
            relay(exe, vm, name)
        elif name in SCOPED:
            scoped(exe, vm, name)
        else:
            require(name in ORDINARY, "unknown case")
            ordinary(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(name) from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "bar permission and lifecycle checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
