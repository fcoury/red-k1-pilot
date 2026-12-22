"""Exercise permissions, lifecycle ordering, conflicts and restart in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import fcntl
import json
import os
import signal
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_x import (
    HERE,
    ROOT,
    WORK,
    PLUGIN,
    launch,
    start,
    end,
    wait,
    send,
    command,
    rows,
    arguments,
    saved_session,
    fixed,
    encode,
)
from verify_x import host, verify, require
from verify_g import expect
from reference_r import snapshot
from cases_r import entry, case

sys.path.insert(0, str(ROOT / "examples/session-save"))
import preview

GUEST = "session_restore"
FLAGS = ["--grant-session-save", GUEST]
PEERS = [
    "many-workers",
    "signal",
    "ack",
    "legacy",
    "save-order",
    "reject",
    "no",
    "extra",
    "different",
    "nonbool",
    "substitute",
    "broken",
    "partial",
    "repeated",
    "hang",
    "slow-save",
    "orphan",
]
DENY = [
    "other-owner",
    "unload",
    "reload",
    "late",
    "discovered",
    "split",
    "many",
    "wrong-root",
    "malicious",
    "after-error",
    "no-hook",
]
CONFLICT = ["replaced", "created", "removed", "link", "hardlink", "private", "locked", "oversized"]
NORMAL = [
    "workspace",
    "legacy-fallback",
    "scoped-first",
    "readonly",
    "save-only",
    "both",
    "failed-quit",
    "interrupt",
    "privacy",
    "managed-key",
    "preview",
    "ctrl-q",
    "fast",
]
REVIEW = [
    "wide-integer",
    "small-integer",
    "numeric-control",
    "abandoned",
    "saved-name",
    "early-quit",
]
ALL = [*PEERS, *DENY, *CONFLICT, *NORMAL, *REVIEW]


def seed(path, entries=None):
    data = {
        "red_plugin_state": 1,
        "owners": {GUEST: entries or {"keep": "old"}, "other": {"preserve": 17}},
    }
    path.write_bytes(encode(data))
    path.chmod(0o600)
    return data


def prepare(root):
    (root / PLUGIN.name).write_bytes(PLUGIN.read_bytes())
    (root / "a.txt").write_text("first value\nonly here\n")
    (root / "b.txt").write_text("second value\nother line\n")


def ready(run):
    start(run)
    wait(run, lambda s: "Loaded session_restore" in s[-1])


def finish(run, fail=False, cmd="qa!"):
    before = time.monotonic()
    if cmd == "ctrl-q":
        run("send-keys", "-t", "pilot", "C-q")
    elif cmd:
        command(run, cmd)
    while True:
        status = run(
            "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
        ).strip()
        if status.startswith("1 "):
            break
        require(time.monotonic() - before < 4.7, "unbounded shutdown")
        time.sleep(0.015)
    require(status == ("1 1" if fail else "1 0"), str((cmd, status, rows(run)[-3:])))
    if fail:
        # tmux may scroll the first line when adding its dead-pane notice.
        output = run("capture-pane", "-S", "-", "-p", "-t", "pilot")
        require("Session save failed" in output, "missing exit warning: " + repr(output[:130]))
    return time.monotonic() - before


def peer(root, exe, name):
    program = root / "peer"
    program.write_text(f"#!{sys.executable} -ISB\n" + (HERE / "probe_x.py").read_text())
    program.chmod(0o700)
    (root / "scenario").write_text(name)
    state = root / "state.json"
    seed(state)
    before = state.read_bytes()
    flags = arguments(program, True)
    if name == "legacy":
        flags = flags[:-2]
    if name == "many-workers":
        for i in range(15):
            (root / f"other{i}.lua").write_text("-- test peer")
            flags.extend(["--plugin", f"other{i}.lua"])
    success = name in ("ack", "save-order", "legacy", "reject")
    with launch(exe, root, [*flags, "a.txt", "b.txt"]) as run:
        if name == "many-workers":
            start(run)
            wait(run, lambda s: "Loaded other14" in s[-1])
        else:
            ready(run)
        send(run, "iUNSAVED<Esc>")
        wait(run, lambda s: "[+]" in s[-2])
        if name == "reject":
            command(run, "q")
            wait(run, lambda s: "Unwritten changes" in s[-1])
            require(state.read_bytes() == before, "rejected quit wrote state")
        if name == "signal":
            pid = int(run("display-message", "-p", "-t", "pilot", "#{pane_pid}"))
            command(run, "qa!")
            wait(run, lambda _: (root / "capturing").exists())
            os.kill(pid, signal.SIGTERM)
            elapsed = finish(run, True, None)
        else:
            elapsed = finish(
                run, not success, "wq" if name in ("save-order", "slow-save") else "qa!"
            )
    log = list(map(json.loads, (root / "log").read_text().splitlines()))
    if name == "legacy":
        require(
            [m["op"] for m in log] == ["load", "exit"] and "snapshot" not in log[-1], "legacy exit"
        )
    else:
        captures = [m for m in log if m["op"] == "capture"]
        require(
            len(captures) == 1 and (name == "many-workers" or log[-1] == captures[0]),
            "duplicate hook",
        )
        require(
            "UNSAVED" not in str(captures[0]) and "first value" not in str(captures[0]),
            "document leaked",
        )
        require(
            captures[0]["snapshot"]["buffers"][0]["dirty"]
            == (name not in ("save-order", "slow-save")),
            "dirty bit",
        )
    if name == "save-order":
        require(
            [(m["op"], m.get("name")) for m in log]
            == [("load", None), ("event", "file:saved"), ("capture", None)],
            "save ordering",
        )
    if name in ("hang", "slow-save", "many-workers"):
        require(2.5 < elapsed < 3.95, "wrong total deadline")
    if name in ("orphan", "signal"):
        time.sleep(0.8)
        require(not (root / "survived").exists(), "orphan outlived editor")
    if success and name != "legacy":
        kept = saved_session(root, True)["buffers"]
        require(
            len(kept) == (2 if name == "save-order" else 1) and all(not b["dirty"] for b in kept),
            "bad subset",
        )
    else:
        require(state.read_bytes() == before, "failed hook changed state")


def deny(root, exe, vm, name):
    state = root / "state.json"
    seed(state)
    before = state.read_bytes()
    flags = arguments(vm, True)
    paths = ["a.txt"]
    if name == "other-owner":
        flags[-1] = "impostor"
    if name == "late":
        flags = flags[:2] + flags[4:]
    if name == "discovered":
        pkg = root / "pkgs" / GUEST
        pkg.mkdir(parents=True)
        (pkg / "red-plugin.toml").write_text(
            '[plugin]\nid="session_restore"\nname="Restore"\nversion="1.0.0"\nentry="init.lua"\nred_api="^0.23.0"\n'
        )
        (pkg / "init.lua").write_bytes(PLUGIN.read_bytes())
        flags[2:4] = ["--plugin-dir", "pkgs"]
    if name == "wrong-root":
        (root / "sub").mkdir()
        flags += ["--root", "sub"]
    if name == "many":
        paths = [f"doc{i}.txt" for i in range(17)]
        for f in paths:
            (root / f).write_text("hi\n")
    if name in ("malicious", "after-error"):
        write = 'ctx.storage.set("latest", snapshot)'
        replace = (
            'snapshot.cwd="/other"\n' + write if name == "malicious" else write + '\nerror("late")'
        )
        (root / PLUGIN.name).write_text(PLUGIN.read_text().replace(write, replace))
    if name == "no-hook":
        (root / PLUGIN.name).write_text('require("red").command{name="X",run=function()end}')
    with launch(exe, root, [*flags, *paths]) as run:
        if name == "late":
            start(run)
            expect(run, "plugin-load " + PLUGIN.name, "Loaded " + GUEST)
        else:
            ready(run)
        if name == "unload":
            expect(run, "plugin-unload " + GUEST, "Unloaded " + GUEST)
        if name == "reload":
            expect(run, "plugin-reload " + GUEST, "Loaded " + GUEST)
        if name == "split":
            command(run, "vsplit")
            wait(run, lambda s: "[2/2]" in s[-2])
        finish(run, True)
    require(state.read_bytes() == before, "unauthorized save")


def conflict(root, exe, vm, name):
    state = root / "state.json"
    if name != "created":
        seed(state, {"padding": "a" * (512 * 1024 - 220)} if name == "oversized" else None)
    with launch(exe, root, [*arguments(vm, True), "a.txt"]) as run:
        ready(run)
        lock = None
        if name in ("replaced", "created"):
            seed(state, {"new": "other process"})
        if name == "removed":
            state.unlink()
        if name == "link":
            state.rename(root / "original")
            state.symlink_to("original")
        if name == "hardlink":
            os.link(state, root / "another")
        if name == "private":
            state.chmod(0o644)
        if name == "locked":
            lock = state.open("r+")
            fcntl.flock(lock, fcntl.LOCK_EX)
        before = state.read_bytes() if state.exists() else None
        try:
            finish(run, True)
        finally:
            if lock:
                lock.close()
    require(
        (state.read_bytes() if state.exists() else None) == before, "concurrent update overwritten"
    )


def workspace(root, exe, vm):
    path = root / "shared.json"
    initial = seed(path)
    for folder, file in [("one", "a.txt"), ("two", "b.txt")]:
        cwd = root / folder
        cwd.mkdir()
        prepare(cwd)
        argv = arguments(vm, True)
        argv[5] = str(path)
        with launch(exe, cwd, [*argv, file]) as run:
            ready(run)
            send(run, "jl")
            wait(run, lambda s: "2:2" in s[-2])
            end(run, "q")
    data = json.loads(path.read_bytes())
    require(
        data["owners"]["other"] == initial["owners"]["other"]
        and data["owners"][GUEST]["keep"] == "old",
        "owner storage lost",
    )
    for folder, file in [("one", "a.txt"), ("two", "b.txt")]:
        cwd = root / folder
        require("latest:" + str(cwd) in data["owners"][GUEST], "lost workspace")
        argv = arguments(vm, False)
        argv[5] = str(path)
        with launch(exe, cwd, argv) as run:
            start(run)
            wait(run, lambda s: file in s[-2] and "2:2" in s[-2])
            end(run, "q")
    require(data == json.loads(path.read_bytes()), "restore changed shared file")


def normal(root, exe, vm, name):
    if name == "workspace":
        return workspace(root, exe, vm)
    state = root / "state.json"
    key = "latest:" + str(root)
    saved = snapshot(root, case("first", [entry(0, "a.txt")], 0))
    other = snapshot(root, case("other", [entry(0, "b.txt")], 0))
    entries = {"latest": saved}
    if name != "legacy-fallback":
        entries[key] = other
    seed(state, entries)
    before = state.read_bytes()
    flags = arguments(vm, name not in ("legacy-fallback", "readonly", "scoped-first", "both"))
    if name == "both":
        flags += FLAGS
    paths = [] if name in ("legacy-fallback", "scoped-first", "save-only", "both") else ["a.txt"]
    if name == "privacy":
        for path in (".hidden", "token.key", "skip.txt", "inside.txt"):
            (root / path).write_text("private text")
        (root / ".gitignore").write_text("skip.txt\n")
        (root / "sub").mkdir()
        (root / "sub/nested").write_text("other")
        os.link(root / "inside.txt", root / "alias")
        paths += [".hidden", "token.key", "skip.txt", "inside.txt", "sub/nested", "missing.txt"]
    if name == "managed-key":
        with (root / PLUGIN.name).open("a") as f:
            f.write(
                '\nred.command{name="Attack",run=function(ctx) local _,err=ctx.storage.set('
                + json.dumps(key)
                + ',{}) ctx.ui.message(err and "denied" or "accepted") end}\n'
            )
    with launch(exe, root, [*flags, *paths]) as run:
        if name == "fast":
            start(run)
        elif name == "save-only":
            start(run)
            wait(run, lambda s: "Loaded session_restore" in s[-1] or "Warning:" in s[-1])
        elif name in ("legacy-fallback", "scoped-first", "both"):
            start(run)
            target = "a.txt" if name == "legacy-fallback" else "b.txt"
            wait(run, lambda s: target in s[-2] and "2:3" in s[-2])
        else:
            ready(run)
        if name == "interrupt":
            pid = int(run("display-message", "-p", "-t", "pilot", "#{pane_pid}"))
            os.kill(pid, signal.SIGTERM)
            finish(run, cmd=None)
        else:
            if name == "save-only":
                time.sleep(0.15)
                require("[No Name]" in rows(run)[-2], "save implied restore")
            if name == "failed-quit":
                send(run, "ix<Esc>")
                command(run, "q")
                wait(run, lambda s: "Unwritten changes" in s[-1])
                require(state.read_bytes() == before, "rejected quit persisted data")
                send(run, "u")
            if name == "managed-key":
                expect(run, "Attack", "denied")
            if name == "both":
                send(run, "h")
            finish(run, cmd="ctrl-q" if name == "ctrl-q" else "q")
    if name in ("legacy-fallback", "readonly", "scoped-first", "interrupt"):
        require(state.read_bytes() == before, "unexpected save")
    else:
        result = saved_session(root, True)
        require(
            json.loads(state.read_bytes())["owners"][GUEST]["latest"] == saved,
            "changed legacy state",
        )
        if name == "save-only":
            require(result["buffers"] == [], "expected empty session")
        elif name == "both":
            require(result["buffers"][0]["cursor"]["x"] == 1, "did not update restored file")
        else:
            require(
                [b["path"] for b in result["buffers"]] == [str(root / "a.txt")], "out-of-scope file"
            )


def demo(exe, vm, root):
    preview.prepare(root)
    with launch(exe, root, preview.command(exe, vm, True)[1:]) as run:
        ready(run)
        command(run, "bn")
        wait(run, lambda s: "notes.txt" in s[-2])
        send(run, "jjll")
        wait(run, lambda s: "3:3" in s[-2])
        end(run, "q")
    before = (root / "session.json").read_bytes()
    with launch(exe, root, preview.command(exe, vm, False)[1:]) as run:
        start(run)
        wait(run, lambda s: "notes.txt" in s[-2] and "3:3" in s[-2])
        end(run, "q")
    require((root / "session.json").read_bytes() == before, "restore changed demo")


def review(root, exe, vm, name):
    state = root / "state.json"
    if name in ("abandoned", "early-quit"):
        saved = snapshot(root, case("saved", [entry(0, "b.txt")], 0))
        if name == "abandoned":
            saved["buffers"][0]["path"] = "missing.txt"
        seed(state, {"latest:" + str(root): saved})
        before = state.read_bytes()
        flags = arguments(vm, False) + FLAGS
        if name == "early-quit":
            # Make the quit request win the race against startup.
            slow = root / "slow"
            slow.write_text(
                f"#!{sys.executable} -ISB\nimport time,os\ntime.sleep(.35)\nos.execv({str(vm)!r},[{str(vm)!r}])\n"
            )
            slow.chmod(0o700)
            flags[1] = str(slow)
        with launch(exe, root, flags) as run:
            start(run)
            if name == "abandoned":
                wait(run, lambda s: "Warning" in s[-1])
            finish(run, cmd="q")
        require(state.read_bytes() == before, "scratch replaced previous saved session")
        return
    if name == "saved-name":
        with launch(exe, root, arguments(vm, True)) as run:
            ready(run)
            send(run, "ihello<Esc>")
            command(run, "w fresh.txt")
            wait(run, lambda s: "Written" in s[-1])
            finish(run, cmd="q")
        require(
            saved_session(root, True)["buffers"][0]["path"] == str(root / "fresh.txt"),
            "save as lost",
        )
        return
    values = {
        "wide-integer": [2**64 + 1],
        "small-integer": [-(2**63) - 1],
        "numeric-control": [0, -(2**63), 2**64 - 1, 1.25, 1e-12, 'a"18446744073709551617'],
    }[name]
    data = seed(state)
    data["owners"]["other"]["values"] = values
    before = encode(data)
    state.write_bytes(before)
    with launch(exe, root, [*arguments(vm, True), "a.txt"]) as run:
        ready(run)
        finish(run, fail=name != "numeric-control")
    require(
        json.loads(state.read_bytes())["owners"]["other"] == data["owners"]["other"],
        "other owner lost precision",
    )
    if name != "numeric-control":
        require(state.read_bytes() == before, "lossy serialization")


def check(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d).resolve()
        if name == "preview":
            demo(exe, vm, root)
        else:
            prepare(root)
            if name in REVIEW:
                review(root, exe, vm, name)
            elif name in PEERS:
                peer(root, exe, name)
            elif name in DENY:
                deny(root, exe, vm, name)
            elif name in CONFLICT:
                conflict(root, exe, vm, name)
            else:
                normal(root, exe, vm, name)
            require(
                (root / "b.txt").read_text() == "second value\nother line\n",
                "second buffer written",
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
        print(mode, len(results[mode]), "capture and shutdown tests passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
