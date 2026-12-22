"""Independent terminal checks for limits, permissions, reloads and failure isolation."""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, WORK
from cases import template, lua, husk
from check import MODES, fixed, verify_builds, program, worker
from terminal_checks import end, invoke, notice, command, project, launch, wait, send, start


def require(value, detail):
    if not value:
        raise ValueError(detail)


def expect(run, text, expected):
    actual = invoke(run, text)
    require(actual == expected, f"{text}: {actual!r}, expected {expected!r}")


def startup(exe, vm):
    with project() as root:
        (root / "tools.lua").write_text(template("agent") + template("command"))
        (root / "second.hk").write_text(husk("HuskHello", "ready"))
        args = [
            "--plugin-host",
            str(vm),
            "--plugin",
            "tools.lua",
            "--plugin",
            "second.hk",
            "--grant",
            "tools/CountBuffers",
        ]
        with launch(exe, root, args + ["a.txt", "b.txt"]) as run:
            start(run)
            wait(run, lambda s: "Loaded second" in s[-1])
            expect(run, "plugins", "tools/CountBuffers second/HuskHello tools/SayHello")
            expect(run, "SayHello name=red", "Hello, red")
            expect(run, "HuskHello", "ready")
            expect(run, "agent tools/CountBuffers dirty=true", "Result: 0")
            send(run, "iX<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
            expect(run, "agent tools/CountBuffers dirty=true", "Result: 1")
            expect(run, "agent second/CountBuffers", "No user grant")
            send(run, "u")
            wait(run, lambda s: "[+]" not in s[-2])
            expect(run, "agent tools/CountBuffers dirty=true", "Result: 0")
            end(run)
        require((root / "a.txt").read_bytes() == b"one\n", "agent changed disk")


def ordered(exe, vm):
    with project() as root:
        (root / "watch.lua").write_text("""local red = require("red")
local seen = ""
red.on("buffer:changed",function() seen = seen .. "E" end)
red.on("file:saved",function(ctx,event)
    seen = seen .. "S" .. event.document_id
    ctx.ui.message(seen)
end)
red.command{name="Trace",run=function(ctx)ctx.ui.message(seen)end}""")
        with launch(exe, root, ["--plugin-host", str(vm), "a.txt", "b.txt"]) as run:
            start(run)
            expect(run, "plugin-load watch.lua", "Loaded watch")
            send(run, "iZ<Esc>")
            wait(run, lambda r: "Zone" in r[0])
            command(run, "w")
            wait(run, lambda r: "[+]" not in r[-2])
            command(run, "bn")
            wait(run, lambda r: "b.txt" in r[-2])
            command(run, "w")
            wait(run, lambda r: "ES1S2" in r[-1])
            expect(run, "Trace", "ES1S2")
            end(run)
        require((root / "a.txt").read_bytes() == b"Zone\n", "saved bytes")
        require((root / "b.txt").read_bytes() == b"two\n", "second buffer changed")


def recovery(exe, vm):
    with project() as root:
        (root / "good.lua").write_text(lua("Fine", "ok"))
        (root / "broken.lua").write_text("while true do end")
        (root / "link.lua").symlink_to("good.lua")
        with launch(exe, root, ["--plugin-host", str(vm), "a.txt"]) as run:
            start(run)
            expect(run, "plugin-load good.lua", "Loaded good")
            expect(run, "plugin-load link.lua", "Plugin load failed")
            expect(run, "plugin-load broken.lua", "Plugin load failed")
            (root / "good.lua").write_text("error('activation failed')")
            expect(run, "plugin-reload good", "Plugin load failed")
            expect(run, "Fine", "ok")
            expect(run, "plugin-unload good", "Unloaded good")
            expect(run, "plugins", "No plugin commands")
            end(run)


def fixture(root):
    exe = root / "probe"
    exe.write_text(f"#!{sys.executable} -B\n" + (HERE / "delay.py").read_text().split("\n", 1)[1])
    exe.chmod(0o700)
    return exe


def load(run, root, name):
    (root / (name + ".lua")).write_text("-- fixture")
    expect(run, "plugin-load " + name + ".lua", "Loaded " + name)


def received(root):
    path = root / "requests.jsonl"
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline:
        if path.exists() and path.read_text().endswith("\n"):
            return [json.loads(s) for s in path.read_text().splitlines()]
        time.sleep(0.005)
    raise TimeoutError("worker did not receive call")


def failure(exe, name):
    with project() as root:
        args = ["--plugin-host", str(fixture(root)), "--grant", "Impure/Impure", "a.txt"]
        with launch(exe, root, args) as run:
            start(run)
            load(run, root, name)
            load(run, root, "Other")
            command(run, "agent Impure/Impure" if name == "Impure" else "plugin " + name)
            received(root)
            if name in ("Late", "Wait", "Timeout"):
                send(run, "iZ<Esc>")
                wait(run, lambda s: "Zone" in s[0], seconds=1.5)
                if name == "Late":
                    expect(run, "plugin-unload Late", "Unloaded Late")
                if name != "Timeout":
                    (root / "release").touch()
            if name == "Wait":
                wait(run, lambda s: s[-1].strip() == "worker Wait")
            elif name != "Late":
                text = notice(run)
                expected = "Read-only violation" if name == "Impure" else "Plugin command failed"
                require(text == expected, f"{name} output {text}")
            if name != "Wait":
                expect(run, "plugins", "Other/Other")
            require("leaked" not in invoke(run, "plugin-log"), "invalid output published")
            expect(run, "plugin Other", "worker Other")
            end(run)
        require((root / "a.txt").read_text() == "one\n", "unexpected write")


def privacy(exe):
    with project() as root:
        args = ["--plugin-host", str(fixture(root)), "--grant", "Agent/Agent", "a.txt", "b.txt"]
        with launch(exe, root, args) as run:
            start(run)
            load(run, root, "Agent")
            load(run, root, "Other")
            expect(run, "agent Other/Other", "No user grant")
            expect(run, "agent Agent/Agent", "Result: 5")
            requests = received(root)
            require(len(requests) == 1, "denied agent call reached child")
            require(
                requests[0]["info"]
                == {"buffers": [{"id": 1, "dirty": False}, {"id": 2, "dirty": False}]},
                "snapshot exposed extra data",
            )
            end(run)


def shutdown(exe):
    with project() as root:
        with launch(exe, root, ["--plugin-host", str(fixture(root)), "a.txt"]) as run:
            start(run)
            load(run, root, "Finish")
            send(run, "iZ<Esc>")
            wait(run, lambda s: "Zone" in s[0])
            end(run, "wq")
        expect_file = root / "a.txt"
        require(expect_file.read_bytes() == b"Zone\n", "missing save")
        records = received(root)
        require(len(records) == 1 and records[0]["name"] == "file:saved", "save order")
        require(
            records[0]["payload"]
            == {"file": str(expect_file), "document_id": 1, "buffer_index": 0},
            "save identity",
        )


def reload_while_busy(exe):
    with project() as root:
        with launch(exe, root, ["--plugin-host", str(fixture(root)), "a.txt"]) as run:
            start(run)
            load(run, root, "Late")
            command(run, "plugin Late")
            received(root)
            expect(run, "plugin-reload Late", "Loaded Late")
            (root / "release").touch()
            expect(run, "plugins", "Late/Late")
            expect(run, "plugin-log", "No plugin messages")
            expect(run, "plugin Late", "worker Late")
            end(run)


def checks(exe, vm):
    startup(exe, vm)
    ordered(exe, vm)
    recovery(exe, vm)
    privacy(exe)
    shutdown(exe)
    reload_while_busy(exe)
    results = [
        "startup, direct invocation, count, undo",
        "edits and saves in order",
        "bad load, symlink and rollback",
        "grants and filtered snapshot",
        "write and quit flushes save",
        "reload discards pending reply",
    ]
    for name in ["WrongId", "Unexpected", "Impure", "Crash", "Wait", "Late", "Timeout"]:
        failure(exe, name)
        results.append(name)
    return results


if __name__ == "__main__":
    fixed()
    scored = "--scored" in sys.argv
    data = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify_builds(data)
    reports = {}
    for mode in MODES:
        reports[mode] = checks(program(mode), worker(mode))
        print(mode, len(reports[mode]), "interactive checks passed", flush=True)
    verify_builds(data)
    (WORK / "live.json").write_text(json.dumps(reports, indent=2) + "\n")
