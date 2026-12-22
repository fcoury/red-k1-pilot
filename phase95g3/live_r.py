"""Exercise actual startup, permission, storage and input behavior in the editor."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_r import PLUGIN, FILES, entry, case
from reference_r import (
    WORK,
    HERE,
    private,
    snapshot,
    launch,
    start,
    send,
    keys,
    command,
    expect,
    rows,
    end,
    fixed,
)
from verify_r import host, require, verify
from verify_g import invoke, wait

OBSERVE = """local red=require("red")
local answer="missing"
red.on("editor:ready",function(ctx)
    local count=ctx.config.get("startup_file_count")
    local resumed=ctx.config.get("startup_session_resumed")
    local cwd=type(ctx.config.get("cwd"))=="string"
    local result=ctx.storage.get("mine")
    answer=count.."/"..tostring(resumed).."/"..tostring(cwd).."/"..result
end)
red.command{name="Report",run=function(ctx) ctx.ui.message(answer) end}
"""
UNSAFE = [
    "not-granted",
    "other-owner",
    "different-root",
    "runtime",
    "dirty",
    "missing",
    "unreadable",
    "ignored",
    "fifo",
    "directory",
    "hidden",
    "link",
    "hardlink",
    "sensitive",
    "binary",
    "invalid-utf8",
    "state",
    "config-link",
    "large",
    "other-directory",
    "nested",
    "parent",
    "bad-index",
    "split",
    "panels",
    "limit",
    "malformed",
]
DELAYED = [
    "typed",
    "undo",
    "escape",
    "paste",
    "command",
    "no-read",
    "forge",
    "explicit",
    "untouched",
]
MOVED = ["state-moved", "state-replaced", "settings-moved", "settings-replaced", "settings-link"]
ALL = ["read", "private", "repeat", "mixed", *UNSAFE, *DELAYED, *MOVED, "departed", "preview"]


def base(root):
    for name, text in FILES.items():
        (root / name).write_text(text)
    (root / PLUGIN.name).write_bytes(PLUGIN.read_bytes())


def args(vm, owner="session_restore"):
    a = ["--plugin-host", str(vm), "--plugin-state", "store.json"]
    if owner:
        a += ["--grant-restore", owner]
    return a


def metadata(exe, vm, root, name):
    data = {
        "red_plugin_state": 1,
        "owners": {"observer": {"mine": "own"}, "other": {"mine": "foreign"}},
    }
    path = root / "store.json"
    path.write_text(json.dumps(data))
    path.chmod(0o600)
    (root / "observer.lua").write_text(OBSERVE)
    paths = ["a.txt", "a.txt", "b.txt"] if name == "repeat" else []
    granted = name != "private"
    flags = args(vm, "observer" if granted else "other") + ["--plugin", "observer.lua", *paths]
    with launch(exe, root, flags) as run:
        start(run)
        wait(run, lambda s: "Loaded observer" in s[-1])
        expect(run, "Report", f"{len(paths)}/false/{str(granted).lower()}/own")
        expect(run, "plugin-reload observer", "Loaded observer")
        expect(run, "Report", f"{len(paths)}/false/false/own")
        end(run)
    require(json.loads(path.read_bytes()) == data, "read mutated private state")


def blocked(exe, vm, root, name):
    leaf = "other.txt"
    path = root / leaf
    path.write_text("untrusted bytes\n")
    extra = []
    if name == "unreadable":
        path.chmod(0)
    if name == "ignored":
        (root / ".gitignore").write_text("other.txt\n")
    if name == "sensitive":
        leaf = "secret.txt"
        path.rename(root / leaf)
    if name == "link":
        leaf = "alias.txt"
        (root / leaf).symlink_to(path)
    if name == "hardlink":
        os.link(path, root / "alias")
    if name == "binary":
        path.write_bytes(b"\0bad")
    if name == "invalid-utf8":
        path.write_bytes(b"\xff")
    if name == "large":
        path.write_bytes(b"f" * 524289)
    if name == "hidden":
        leaf = ".hidden"
        path.rename(root / leaf)
    if name == "missing":
        leaf = "missing.txt"
    if name == "state":
        leaf = "store.json"
    if name == "fifo":
        leaf = "fifo"
        os.mkfifo(root / leaf)
    if name == "directory":
        leaf = "sub"
        (root / leaf).mkdir()
    if name == "config-link":
        path.write_text('theme = "red.json"\n')
        (root / "cfg").symlink_to(path)
        extra = ["--config", "cfg"]
    if name in ("nested", "different-root", "other-directory"):
        (root / "sub").mkdir()
        (root / "sub/other.txt").write_text("outside scope")
        if name == "different-root":
            extra = ["--root", "sub"]
        if name == "nested":
            leaf = "sub/other.txt"
        if name == "other-directory":
            leaf = str(root / "sub/other.txt")
    if name == "parent":
        leaf = "../" + root.name + "/other.txt"
    saved = snapshot(root, case(name, [entry(0, leaf, dirty=name == "dirty")], 0))
    if name == "bad-index":
        saved["buffers"].append(entry(0, "b.txt"))
    if name == "split":
        saved["window_layout"]["root"]["kind"] = "split"
    if name == "panels":
        saved["panels"]["panels"].append({"id": "unsafe"})
    if name == "limit":
        saved["buffers"] = [entry(i, leaf) for i in range(17)]
    if name == "malformed":
        saved["buffers"].append({"path": "a.txt"})
    data = private(root, saved)
    before = data.read_bytes()
    owner = {"not-granted": None, "other-owner": "other"}.get(name, "session_restore")
    flags = args(vm, owner) + extra
    if name != "runtime":
        flags += ["--plugin", PLUGIN.name]
    with launch(exe, root, flags) as run:
        start(run)
        if name == "runtime":
            command(run, "plugin-load " + PLUGIN.name)
        state = wait(run, lambda s: "Warning:" in s[-1] or "Failed:" in s[-1])
        require("[No Name]" in state[-2] and "Failed:" not in state[-1], str(state[-2:]))
        command(run, "bn")
        wait(run, lambda s: "[No Name]" in s[-2] and not s[-1].startswith(":"))
        end(run)
    require(
        data.read_bytes() == before and not (root / "missing.txt").exists(), "state or file created"
    )


def delayed(exe, root, name):
    worker = root / "peer"
    worker.write_text(f"#!{sys.executable} -ISB\n" + (HERE / "probe_r.py").read_text())
    worker.chmod(0o700)
    path = private(root, snapshot(root, case(name)))
    before = path.read_bytes()
    (root / "scenario").write_text(name)
    argv = args(worker) + ["--plugin", PLUGIN.name]
    if name == "explicit":
        argv += ["c.txt"]
    with launch(exe, root, argv) as run:
        start(run)
        if name != "no-read":
            wait(run, lambda s: (root / "waiting").exists())
            if name == "typed":
                send(run, "ihello<Esc>")
            if name == "undo":
                send(run, "ix<Esc>u")
            if name == "escape":
                keys(run, ["Escape"])
            if name == "paste":
                send(run, "i")
                wait(run, lambda s: "INSERT" in s[-2])
                run("send-keys", "-t", "pilot", "Escape", "[200~paste", "Escape", "[201~", "Escape")
            if name == "command":
                send(run, ":hi<Esc>")
            if name in ("typed", "paste"):
                wait(run, lambda s: "[+]" in s[-2])
            if name == "undo":
                wait(run, lambda s: "[+]" not in s[-2])
            (root / "release").touch()
        s = wait(run, lambda s: "finished" in s[-1])
        result = json.loads((root / "answer").read_bytes())
        if name == "untouched":
            require(
                result["ok"]
                and result["value"]["restored"]
                and result["value"]["opened_files"] == ["a.txt", "b.txt"]
                and "b.txt" in s[-2],
                "restore did not finish",
            )
        else:
            require(
                not result["ok"] and ("c.txt" if name == "explicit" else "[No Name]") in s[-2],
                "late restore",
            )
            if name == "typed":
                require("hello" in s[0], "lost typed text")
            if name == "paste":
                require("paste" in s[0], "lost paste")
        end(run)
    require(path.read_bytes() == before, "unexpected storage write")


def moved(exe, vm, root, name):
    # Pause before the actual worker starts, after the editor has read its
    # settings and owner map. Keep a second owner's value out of the view.
    data = private(root, snapshot(root, case(name, [entry(0, "renamed.txt", 0, 0)], 0)))
    content = json.loads(data.read_bytes())
    content["owners"]["private"] = {"token": "TEST_ONLY"}
    data.write_text(json.dumps(content))
    gate = root / "gate"
    gate.write_text(f"""#!{sys.executable} -ISB
import os,time
from pathlib import Path
root=Path(__file__).parent
(root/"paused").touch()
deadline=time.monotonic()+3
while not (root/"release").exists():
    assert time.monotonic()<deadline
    time.sleep(.005)
os.execv({str(vm)!r},[{str(vm)!r}])
""")
    gate.chmod(0o700)
    flags = args(gate) + ["--plugin", PLUGIN.name]
    protected = data
    if name.startswith("settings"):
        protected = root / "conf"
        protected.write_text("# TEST_ONLY\nwrap = false\n")
        link = root / "conf-link"
        link.symlink_to(protected)
        flags += ["--config", link.name if name == "settings-link" else protected.name]
    before = protected.read_bytes()
    with launch(exe, root, flags) as run:
        start(run)
        wait(run, lambda s: (root / "paused").exists())
        moved = root / "renamed.txt"
        protected.rename(moved)
        if name.endswith("replaced"):
            if protected == data:
                private(root, None)
            else:
                protected.write_text("wrap = true\n")
        (root / "release").touch()
        s = wait(
            run, lambda s: any(key in s[-1] for key in ("Warning:", "Failed:", "Session restored"))
        )
        require(
            "[No Name]" in s[-2] and "TEST_ONLY" not in "".join(s) and "Warning:" in s[-1],
            "exposed startup data",
        )
        end(run)
    require(moved.read_bytes() == before, "changed protected file")


def departed(exe, root):
    worker = root / "peer"
    worker.write_text(f"#!{sys.executable} -ISB\n" + (HERE / "probe_r.py").read_text())
    worker.chmod(0o700)
    private(root, snapshot(root, case("child")))
    (root / "scenario").write_text("departed")
    with launch(exe, root, args(worker) + ["--plugin", PLUGIN.name]) as run:
        start(run)
        wait(run, lambda s: (root / "waiting").exists())
        (root / "release").touch()
        s = wait(run, lambda s: "Failed:" in s[-1])
        require("[No Name]" in s[-2], "departed leader restored files")
        end(run)
    time.sleep(0.75)
    require(not (root / "survived").exists(), "abandoned child after failed callback")


def mixed(exe, vm, root):
    saved = snapshot(
        root, case("mixed", [entry(1, "c.txt"), entry(2, ".env"), entry(3, "b.txt")], 3)
    )
    (root / ".env").write_text("hidden value")
    private(root, saved)
    with launch(exe, root, args(vm) + ["--plugin", PLUGIN.name]) as run:
        start(run)
        wait(run, lambda s: "b.txt" in s[-2] and "xyz b" in s[1])
        for f in ("c.txt", "b.txt"):
            command(run, "bn")
            wait(run, lambda s: f in s[-2])
        end(run)


def check(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        if name == "preview":
            sys.path.insert(0, str(HERE.parent / "examples/session"))
            import preview

            preview.prepare(root)
            before = {p: p.read_bytes() for p in root.iterdir()}
            with launch(exe, root, preview.command(exe, vm)[1:]) as run:
                start(run)
                wait(run, lambda s: "welcome.md" in s[-2] and "3:12" in s[-2])
                command(run, "bn")
                wait(run, lambda s: "notes.txt" in s[-2] and "4:6" in s[-2])
                command(run, "bp")
                wait(run, lambda s: "welcome.md" in s[-2] and "3:12" in s[-2])
                end(run)
            require(all(p.read_bytes() == v for p, v in before.items()), "changed demo data")
            return name
        base(root)
        if name in MOVED:
            moved(exe, vm, root, name)
        elif name == "departed":
            departed(exe, root)
        elif name in UNSAFE:
            blocked(exe, vm, root, name)
        elif name in DELAYED:
            delayed(exe, root, name)
        elif name == "mixed":
            mixed(exe, vm, root)
        else:
            metadata(exe, vm, root, name)
        require(
            all((root / f).read_bytes() == t.encode() for f, t in FILES.items()), "document write"
        )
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
        print(mode, len(results[mode]), "startup and isolation probes passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
