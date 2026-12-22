"""Test the integrated UI, history, permissions and delayed responses."""

from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import (
    HERE,
    WORK,
    host,
    require,
    flags,
    command,
    invoke,
    end,
    send,
    wait,
    start,
    launch,
    rows,
    verify,
    fixed,
)
from fixtures import TEMPLATE, script, change, apply


@contextmanager
def project():
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        (root / "doc.md").write_bytes(b"one\n")
        (root / "other.md").write_bytes(b"two\n")
        yield root


def expect(run, cmd, expected):
    actual = invoke(run, cmd)
    require(actual == expected, f"{cmd!r}: {actual!r}, expected {expected!r}")


def grants(exe, vm):
    with project() as root:
        (root / "edit.lua").write_text(TEMPLATE.read_text())
        (root / "spy.lua").write_text("""local r=require("red")
r.command{name="Spy",agent=true,result="integer",run=function(ctx)
    local d,err=ctx.documents.snapshot()
    if not d then return nil,err end
    ctx.ui.message("read")
    return d.document.revision
end}""")
        args = flags(vm, "other/MarkDocument", "edit/UnmarkDocument") + ["--grant", "spy/Spy"]
        with launch(exe, root, args + ["doc.md"]) as run:
            start(run)
            expect(run, "plugin-load edit.lua", "Loaded edit")
            expect(run, "plugin-load spy.lua", "Loaded spy")
            expect(run, "MarkDocument", "Warning: MarkDocument: Document access denied")
            expect(run, "Spy", "Warning: Spy: Document access denied")
            expect(run, "agent spy/Spy", "Read-only violation")
            require("[+]" not in rows(run)[-2], "denied edit made dirty")
            end(run, "wq")
        require((root / "doc.md").read_bytes() == b"one\n", "denied write")


def history(exe, vm):
    with project() as root:
        src = apply([change(0, 1, "A"), change(2, 3, "B")])
        (root / "batch.lua").write_text(src)
        with launch(exe, root, flags(vm, "batch/Run") + ["doc.md"]) as run:
            start(run)
            expect(run, "plugin-load batch.lua", "Loaded batch")
            expect(run, "Run", "applied 2")
            wait(run, lambda r: "AnB" in r[0] and "[+]" in r[-2])
            require((root / "doc.md").read_bytes() == b"one\n", "implicit write")
            send(run, "u")
            wait(run, lambda r: "one" in r[0] and "[+]" not in r[-2])
            run("send-keys", "-t", "pilot", "C-r")
            wait(run, lambda r: "AnB" in r[0] and "[+]" in r[-2])
            end(run, "wq")
        require((root / "doc.md").read_bytes() == b"AnB\n", "history replay")


def unsaved(exe, vm):
    with project() as root:
        (root / "edit.lua").write_text(TEMPLATE.read_text())
        (root / "read.lua").write_text(script("return report(d.text:sub(1, 4))"))
        args = flags(vm, "read/Run", "edit/MarkDocument", "edit/UnmarkDocument")
        with launch(exe, root, args + ["doc.md"]) as run:
            start(run)
            expect(run, "plugin-load edit.lua", "Loaded edit")
            expect(run, "plugin-load read.lua", "Loaded read")
            send(run, "iX<Esc>")
            wait(run, lambda r: "Xone" in r[0])
            expect(run, "Run", "Xone")
            expect(run, "MarkDocument", "Document updated")
            require("✓ Xone" in rows(run)[0], "mark missing")
            expect(run, "UnmarkDocument", "Document updated")
            require("Xone" in rows(run)[0] and "[+]" in rows(run)[-2], "lost unsaved edit")
            end(run, "wq")
        require((root / "doc.md").read_bytes() == b"Xone\n", "incorrect save")


def superseded(exe, vm):
    with project() as root:
        (root / "edit.lua").write_text(TEMPLATE.read_text())
        args = flags(vm, "edit/MarkDocument", "edit/UnmarkDocument")
        with launch(exe, root, args + ["doc.md"]) as run:
            start(run)
            expect(run, "plugin-load edit.lua", "Loaded edit")
            expect(run, "MarkDocument", "Document updated")
            send(run, "0iY<Esc>")
            wait(run, lambda r: "Y✓ one" in r[0])
            answer = invoke(run, "UnmarkDocument")
            require("no longer" in answer, f"expected stale transaction: {answer}")
            end(run, "wq")
        require((root / "doc.md").read_text() == "Y✓ one\n", "undid a user change")


def ownership(exe, vm):
    with project() as root:
        issue = apply([change(0, 1, "Z")], after="return report(result.transaction_id)")
        undo = """local red=require("red")
red.command{name="UndoMine",args={id="string"},run=function(ctx,args)
    local ok,e=ctx.documents.undo{transaction_id=args.id}
    ctx.ui.message(ok and "restored" or e.message)
end}"""
        (root / "maker.lua").write_text(issue + "\n" + undo)
        (root / "other.lua").write_text(undo.replace("UndoMine", "UndoOther"))
        args = flags(vm, "maker/Run", "maker/UndoMine", "other/UndoOther")
        with launch(exe, root, args + ["doc.md"]) as run:
            start(run)
            expect(run, "plugin-load maker.lua", "Loaded maker")
            expect(run, "plugin-load other.lua", "Loaded other")
            token = invoke(run, "Run")
            require("Zne" in rows(run)[0] and token, "transaction missing")
            denied = "plugin cannot undo a transaction owned by another actor"
            expect(run, "UndoOther id=" + token, denied)
            expect(run, "UndoMine id=" + token, "restored")
            require("one" in rows(run)[0] and "[+]" not in rows(run)[-2], "owner undo failed")
            second = invoke(run, "Run")
            require(second != token, "transaction id reused")
            expect(run, "plugin-reload maker", "Loaded maker")
            expect(run, "UndoMine id=" + second, denied)
            end(run, "wq")
        require((root / "doc.md").read_text() == "Zne\n", "foreign undo changed the file")


def bounds(exe, vm):
    with project() as root:
        data = b"a" * (512 * 1024)
        path = root / "doc.md"
        path.write_bytes(data)
        (root / "full.lua").write_text(apply([change(0, 0, "x"), change(2, 3, "Z")]))
        with launch(exe, root, flags(vm, "full/Run") + ["doc.md"]) as run:
            start(run)
            expect(run, "plugin-load full.lua", "Loaded full")
            expect(run, "Run", "document too large")
            require("[+]" not in rows(run)[-2], "partial edit on overflow")
            end(run, "wq")
        require(path.read_bytes() == data, "earlier replacement survived a failed transaction")


def observers(exe, vm):
    with project() as root:
        (root / "edit.lua").write_text(TEMPLATE.read_text())
        (root / "watch.lua").write_text("""local red=require("red")
local changes=0
red.on("buffer:changed",function() changes=changes+1 end)
red.command{name="Changes",run=function(ctx) ctx.ui.message("seen "..changes) end}
""")
        server = root / "server"
        source = (HERE.parent / "phase8/server.py").read_text()
        server.write_text(f"#!{sys.executable} -B\n" + source.split("\n", 1)[1])
        server.chmod(0o700)
        (root / "options.json").write_text('{"sync":2}')
        args = flags(vm, "edit/MarkDocument", "edit/UnmarkDocument")
        with launch(exe, root, [*args, "--lsp", str(server), "doc.md"]) as run:
            start(run)
            deadline = time.monotonic() + 3
            while (
                not (root / "events.jsonl").exists()
                or "didOpen" not in (root / "events.jsonl").read_text()
            ):
                require(time.monotonic() < deadline, "server startup")
                time.sleep(0.01)
            for owner in ("edit", "watch"):
                expect(run, "plugin-load " + owner + ".lua", "Loaded " + owner)
            expect(run, "MarkDocument", "Document updated")
            expect(run, "Changes", "seen 1")
            expect(run, "UnmarkDocument", "Document updated")
            expect(run, "Changes", "seen 2")
            end(run)
        messages = list(map(json.loads, (root / "events.jsonl").read_text().splitlines()))
        changes = [m["text"] for m in messages if m["method"] == "textDocument/didChange"]
        require(changes == ["✓ one\n", "one\n"], "server diverged on plugin edits")
        require(not any(m["method"] == "textDocument/didSave" for m in messages), "implicit save")


def delayed(exe, action):
    with project() as root:
        probe = root / "probe"
        probe.write_text(
            f"#!{sys.executable} -B\n" + (HERE / "delayed.py").read_text().split("\n", 1)[1]
        )
        probe.chmod(0o700)
        name = action
        (root / (name + ".lua")).write_text("-- fixture")
        args = flags(probe, f"{name}/{name}") + ["doc.md", "other.md"]
        with launch(exe, root, args) as run:
            start(run)
            expect(run, "plugin-load " + name + ".lua", "Loaded " + name)
            command(run, "plugin " + name)
            deadline = time.monotonic() + 2
            while not (root / "started").exists():
                require(time.monotonic() < deadline, "worker did not start")
                time.sleep(0.005)
            if action == "Edit":
                send(run, "iX<Esc>")
                wait(run, lambda s: "Xone" in s[0], seconds=1.5)
            elif action in ("Switch", "Return"):
                command(run, "bn")
                wait(run, lambda s: "other.md" in s[-2])
                if action == "Return":
                    command(run, "bp")
                    wait(run, lambda s: "doc.md" in s[-2])
            elif action == "Reload":
                command(run, "e!")
                wait(run, lambda s: not s[-1].startswith(":") and "one" in s[0])
            elif action == "Unload":
                expect(run, "plugin-unload " + name, "Unloaded " + name)
            elif action == "Replace":
                expect(run, "plugin-reload " + name, "Loaded " + name)
            (root / "release").touch()
            if action not in ("Unload", "Replace"):
                wait(
                    run,
                    lambda s: s[-1].strip()
                    in ("Document changed", "Plugin command failed", "Document access denied"),
                    seconds=4,
                )
            else:
                time.sleep(0.1)
            require("WRONG" not in rows(run)[0], "stale mutation")
            if action == "Switch":
                command(run, "bp")
                wait(run, lambda s: "doc.md" in s[-2])
            end(run, "wq")
        require((root / "other.md").read_bytes() == b"two\n", "changed other buffer")
        expected = b"Xone\n" if action == "Edit" else b"one\n"
        require((root / "doc.md").read_bytes() == expected, "changed original buffer")


def checks(exe, vm):
    reports = []
    for test in (grants, history, unsaved, superseded, ownership, bounds, observers):
        test(exe, vm)
        reports.append(test.__name__)
    for action in ("Edit", "Switch", "Return", "Reload", "Unload", "Replace", "BadId", "BadCall"):
        delayed(exe, action)
        reports.append(action)
    return reports


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    result = {}
    for mode in host.MODES:
        result[mode] = checks(host.program(mode), host.worker(mode))
        print(mode, len(result[mode]), "terminal probes passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(result, indent=2) + "\n")
