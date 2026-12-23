"""Run native progress, input and ownership probes on disposable files."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_p import (
    HERE,
    ROOT,
    WORK,
    PLUGIN,
    DOC,
    fixed,
    install,
    launch,
    start,
    send,
    wait,
    rows,
    ready,
    deliver,
    end,
    command,
)
from cases_p import case
from verify_p import host, require, verify
from verify_g import expect, showing, dismissed, keys
from terminal import environment

BAD = ["control", "c1", "extra", "color", "bold", "long", "rows", "bytes", "stale"]
PEERS = [*BAD, "forged", "death", "clear", "late"]
ALL = [
    *PEERS,
    "reload",
    "switch",
    "typing",
    "dual",
    "isolation",
    "burst",
    "pressure",
    "denied",
    "malformed",
    "early",
    "preview",
    "permissions",
    "dialog",
]
OBSERVER = """local red=require("red")
local seen="blind"
red.on("lsp:progress",function(ctx,e)
 assert(not ctx.snapshot.viewport())
 seen=table.concat({e.lsp_client.name,e.kind,e.message,tostring(e.percentage),
     tostring(e.cancellable),type(e.token),tostring(e.lsp_client.workspace_root)},"|")
end)
red.command{name="ReportOWNER",run=function(ctx)ctx.ui.message(seen)end}
"""


def task(kind="begin", **value):
    return dict(token="project", value=dict(kind=kind, **value))


def absent(run):
    time.sleep(0.15)
    require(not any("task" in line or "Indexing" in line for line in rows(run)[:-2]), "stale paint")


def peer(exe, root, name):
    worker = root / "peer"
    worker.write_text(f"#!{sys.executable} -ISB\n" + (HERE / "peer_p.py").read_text())
    worker.chmod(0o700)
    (root / "scenario").write_text(name)
    (root / "guest.lua").write_text("-- disposable")
    (root / "sample.rs").write_text(DOC)
    args = ["--plugin-host", str(worker), "--plugin", "guest.lua"]
    if name != "forged":
        args += ["--grant-progress", "guest"]
    with launch(exe, root, [*args, "sample.rs"]) as run:
        start(run)
        if name == "forged":
            wait(run, lambda s: "Failed: guest" in s[-1])
        else:
            wait(run, lambda s: "visible task" in s[-3])
            if name == "death":
                (root / "release").touch()
            else:
                send(run, "j")
                if name == "late":
                    wait(run, lambda s: (root / "waiting").exists())
                    expect(run, "plugin-unload guest", "Unloaded guest")
                    (root / "release").touch()
                elif name in BAD:
                    wait(run, lambda s: "Failed: guest" in s[-1])
            wait(run, lambda s: "visible task" not in s[-3])
        absent(run)
        end(run)


def permissions(exe, vm, root):
    flags = ["--plugin-host", str(vm), "--grant-progress", "fidget"]
    plugin = ["--plugin", "fidget.lua"]
    for args, reason in [
        (flags, "explicit --plugin"),
        (flags + plugin + plugin, "Ambiguous progress"),
        (flags + plugin + flags[2:], "Duplicate progress"),
        (flags[2:] + plugin, "requires --plugin-host"),
        (flags + plugin + ["--grant-viewport", "fidget"], "different owners"),
        (flags + ["--plugin-dir", "."], "explicit --plugin"),
        (flags[:-1] + ["../fidget"], "requires OWNER"),
    ]:
        trial = subprocess.run(
            [exe, *args],
            cwd=root,
            env=environment(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
        )
        require(trial.returncode != 0 and reason in (trial.stdout + trial.stderr).decode(), reason)


def preview(exe, vm, root):
    demo = runpy.run_path(str(ROOT / "examples/progress/preview.py"))
    demo["prepare"](root)
    stop = threading.Event()
    driver = threading.Thread(target=demo["feed"], args=(root, stop))
    with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
        driver.start()
        try:
            start(run)
            wait(run, lambda s: "Indexing" in s[-4])
            send(run, "j")
            wait(run, lambda s: "2:1" in s[-2])
            wait(run, lambda s: "Checking" in s[-5] and "Reading symbols" in s[-4])
            end(run)
        finally:
            stop.set()
            driver.join()


def exercise(exe, vm, root, name):
    if name in PEERS:
        return peer(exe, root, name)
    if name == "permissions":
        return permissions(exe, vm, root)
    if name == "preview":
        return preview(exe, vm, root)
    cfg, _, args = install(root, case(name), vm)
    src = root / PLUGIN.name
    if name == "denied":
        del args[4:6]
    if name == "early":
        deliver(root, 0, task(title="Indexing"))
    if name == "dual":
        (root / "indent_guides.lua").write_bytes((PLUGIN.parent / "indent_guides.lua").read_bytes())
        args += ["--plugin", "indent_guides.lua", "--grant-viewport", "indent_guides"]
    if name == "dialog":
        (root / "theme_browser.lua").write_bytes((PLUGIN.parent / "theme_browser.lua").read_bytes())
        args += ["--plugin", "theme_browser.lua"]
    if name == "isolation":
        src.write_text(OBSERVER.replace("OWNER", "First"))
        (root / "blind.lua").write_text(OBSERVER.replace("OWNER", "Other"))
        args += ["--plugin", "blind.lua"]
    (root / "other.txt").write_text("other\n")
    with launch(exe, root, [*args, "sample.rs", "other.txt"], settings=cfg) as run:
        ready(root, run, vm if name not in ("dual", "denied", "isolation", "dialog") else None)
        if name == "denied":
            wait(run, lambda s: "Plugin load failed" in s[-1])
            deliver(root, 0, task(title="Indexing"))
            absent(run)
        elif name == "isolation":
            # A second owner cannot register the privileged subscription.
            wait(run, lambda s: "Plugin load failed" in s[-1])
            deliver(
                root,
                0,
                dict(
                    task(message="test", percentage=5, cancellable=True),
                    lsp_client=dict(name="spoof", workspace_root="forged"),
                ),
            )
            wait(run, lambda s: (root / "sent-0").exists())
            time.sleep(0.1)
            expect(run, "ReportFirst", "rust|begin|test|5|true|string|nil")
            expect(run, "plugin-load blind.lua", "Plugin load failed")
        else:
            if name == "dual":
                wait(run, lambda s: "Loaded indent_guides" in s[-1] and "│" in s[1])
            if name == "dialog":
                wait(run, lambda s: "Loaded theme_browser" in s[-1])
            if name != "early":
                deliver(root, 0, task(title="Indexing"))
            wait(run, lambda s: "Indexing" in s[-4])
            if name == "reload":
                src.write_text("invalid lua = ")
                expect(run, "plugin-reload fidget", "Plugin load failed")
                deliver(root, 1, task("report", message="Still here"))
                wait(run, lambda s: "Still here Indexing" in s[-4])
                src.write_bytes(PLUGIN.read_bytes())
                expect(run, "plugin-reload fidget", "Loaded fidget")
                absent(run)
                deliver(root, 2, task(title="Indexing"))
                wait(run, lambda s: "Indexing" in s[-4])
                expect(run, "plugin-unload fidget", "Unloaded fidget")
                absent(run)
                expect(run, "plugin-load fidget.lua", "Plugin load failed")
            if name == "dual":
                expect(run, "plugin-unload fidget", "Unloaded fidget")
                wait(run, lambda s: "Indexing" not in s[-4] and "│" in s[1])
            if name == "dialog":
                command(run, "ThemeBrowser")
                wait(run, lambda s: showing(s, "Themes"))
                deliver(root, 1, task("end", message="Finished"))
                keys(run, ["Escape"])
                dismissed(run)
                wait(run, lambda s: "Finished Indexing" in s[-4])
            if name == "typing":
                send(run, "iText<Esc>")
                wait(
                    run,
                    lambda s: "Textfn main()" in s[0] and "[+]" in s[-2] and "Indexing" in s[-4],
                )
                send(run, "u")
                wait(run, lambda s: "Textfn" not in s[0] and "[+]" not in s[-2])
            if name == "switch":
                command(run, "bn")
                wait(run, lambda s: "other.txt" in s[-2] and "Indexing" in s[-4])
                deliver(root, 1, task("report", message="Next"))
                wait(run, lambda s: "Next Indexing" in s[-4] and "rust " in s[-3])
            if name == "malformed":
                invalid = [dict(token="project", value=x) for x in [False, 42, None, "raw"]]
                deliver(
                    root,
                    1,
                    *invalid,
                    task("report", message="\033[2J"),
                    task("report", message="ok"),
                )
                wait(run, lambda s: "ok Indexing" in s[-4])
            if name == "pressure":
                deliver(
                    root,
                    1,
                    *(task(title=f"Job {i}") for i in range(129)),
                    task("end", message="Final"),
                )
                send(run, "j")
                wait(run, lambda s: "2:1" in s[-2] and "Final Job 128" in s[-4] and "✔" in s[-3])
            if name == "burst":
                deliver(
                    root,
                    1,
                    *(task("report", message=str(i)) for i in range(250)),
                    task("end", message="Finished"),
                )
                send(run, "j")
                wait(
                    run, lambda s: "2:1" in s[-2] and "Finished Indexing" in s[-4] and "✔" in s[-3]
                )
        end(run)


def check(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        exercise(exe, vm, root, name)
        if (root / "sample.rs").exists() and name != "preview":
            require((root / "sample.rs").read_bytes() == DOC.encode(), "unexpected disk change")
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
        print(mode, len(ALL), "native progress probes passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
