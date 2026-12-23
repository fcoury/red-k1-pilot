"""Native workspace symbol ownership, replacement, stale response and input checks."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_w import (
    ROOT,
    HERE,
    WORK,
    PLUGIN,
    COMMAND,
    fixed,
    install,
    launch,
    start,
    ready,
    rows,
    wait,
    showing,
    opened,
    stable,
    keys,
    send,
    command,
    invoke,
    respond,
    request,
)
from reference_w import end as quit_editor
from cases_w import case, symbol, FILES
from verify_w import host, require, verify
from verify_g import expect, dismissed
from terminal import environment

INVALID = [
    "count",
    "seq",
    "handle",
    "id",
    "call",
    "uri",
    "label",
    "kind",
    "position",
    "busy",
    "offset",
    "metadata",
    "duplicate",
]
QUERIES = ["delay", "echo", "timer", "changed-query", "replay", "not-busy"]
RELAY = [
    *INVALID,
    *QUERIES,
    "forged-target",
    "orphan",
    "hold",
    "race",
    "slow",
    "die",
    "batch",
    "visibility",
]
STALE = [
    "escape",
    "cancel-query",
    "cancel-result",
    "repeat",
    "immediate",
    "backspace",
    "fast",
    "empty",
    "many",
    "reload",
    "resize",
    "dirty",
    "path-change",
    "swap",
]
FAILURES = [
    "no-server",
    "unsupported",
    "timeout",
    "failure",
    "invalid-result",
    "surrogate",
    "control",
    "foreign-only",
    "stray",
    "disconnect",
]
SCOPE = [
    "wrong-command",
    "document-only",
    "workspace-only",
    "scope",
    "permissions",
    "outside",
    "late-file",
    "both",
]
ALL = [*RELAY, *STALE, *FAILURES, *SCOPE, "preview"]
ALPHA = symbol("alpha", 5)
OTHER = symbol("alpha", 1, file="other.rs")
GOAL = symbol("print_it", 1, file="other.rs")
DOC = "LspDocumentSymbols"


def correct(s, file="sample.rs", pos="1:1"):
    return not showing(s) and file in s[-2] and s[-2].rstrip().endswith(" " + pos)


def unchanged(run):
    time.sleep(0.12)
    screen = rows(run)
    require(correct(screen) and "[+]" not in screen[-2], f"unexpected navigation {screen[-2:]}")


def begin(root, run, index=0):
    command(run, COMMAND)
    if index == 0:
        return request(root, run, 0, "")
    wait(run, lambda s: showing(s) and (root / f"request-{index}").exists())


def select(run, file="other.rs", pos="2:4"):
    keys(run, ["Enter"])
    wait(run, lambda s: correct(s, file, pos))


def fail(run):
    wait(run, lambda s: not showing(s) and ("failed" in s[-1].lower() or "denied" in s[-1].lower()))
    unchanged(run)


def first(root, run, c, items):
    begin(root, run)
    respond(root, result=items)
    return stable(run, c)


def relay(exe, vm, name):
    c = case(name)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        gate = Path(tmp)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_w.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))
        with opened(exe, c, peer) as (root, run):
            if name in INVALID:
                begin(root, run)
                respond(root, result=[ALPHA])
                fail(run)
                require(not (gate / "target").exists(), "forged navigation")
                return
            if name == "visibility":
                hidden = symbol("secret-name", 2, file="private.rs")
                (root / "private.rs").write_text("hidden")
                exposed = first(root, run, c, [hidden, GOAL])
                require(
                    exposed["count"] == 1 and "print_it" in exposed["items"][0],
                    "foreign path was visible",
                )
                trace = (gate / "trace").read_text()
                require(
                    "secret-name" not in trace
                    and "private.rs" not in trace
                    and "struct Widget" not in trace,
                    "ungranted data reached worker",
                )
                select(run)
                return
            first(root, run, c, [ALPHA])
            if name in ("forged-target", "orphan"):
                keys(run, ["Enter"])
                wait(run, lambda s: (gate / "target").exists() and not showing(s))
                time.sleep(0.25)
                unchanged(run)
                return
            send(run, "a")
            if name in QUERIES:
                fail(run)
                require(not (root / "request-1").exists(), "worker changed search")
                return
            request(root, run, 1, "a")
            respond(root, 1, result=[OTHER] * (65 if name == "batch" else 1))
            if name in ("die", "slow"):
                fail(run)
                return
            wait(run, lambda s: (gate / "waiting").exists() and showing(s))
            if name == "race":
                send(run, "l")
                time.sleep(0.08)
                (gate / "release").touch()
                request(root, run, 2, "al")
                require(any("sample.rs:6:4" in r for r in rows(run)), "stale set replaced previous")
                select(run, "sample.rs", "6:4")
            else:
                keys(run, ["Enter"])
                time.sleep(0.08)
                (gate / "release").touch()
                wait(run, lambda s: correct(s, "sample.rs", "6:4"))


def stale(exe, vm, name):
    c = case(name)
    with opened(exe, c, vm) as (root, run):
        if name == "path-change":
            expect(run, "w renamed.rs", "Written")
            command(run, COMMAND)
            wait(run, lambda s: not showing(s) and "failed" in s[-1].lower())
            require(not (root / "request-0").exists(), "renamed buffer kept authority")
            return
        if name == "dirty":
            send(run, "iZ<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        if name == "escape":
            req = begin(root, run)
            keys(run, ["Escape"])
            wait(run, lambda s: not showing(s) and (root / f"cancel-{req['id']}").exists())
            respond(root, result=[OTHER])
            unchanged(run)
            begin(root, run, 1)
            respond(root, 1, result=[GOAL])
            stable(run, c)
            select(run)
            return
        if name == "swap":
            begin(root, run)
            p = root / "other.rs"
            with tempfile.TemporaryDirectory(dir=WORK) as td:
                secret = Path(td) / "elsewhere"
                secret.write_text("PRIVATE CONTENT")
                p.rename(root / "saved")
                p.symlink_to(secret)
                respond(root, result=[GOAL])
                view = stable(run, c)
                require(
                    view["preview"] and "PRIVATE CONTENT" not in str(rows(run)),
                    "followed replaced path",
                )
                select(run)
                require(
                    "fn print_it()" in rows(run)[1] and secret.read_text() == "PRIVATE CONTENT",
                    "opened link",
                )
                p.unlink()
                (root / "saved").rename(p)
            return
        first(root, run, c, [ALPHA, GOAL])
        if name == "dirty":
            keys(run, ["Down"])
            select(run)
            command(run, "bp")
            wait(run, lambda s: "[+]" in s[-2] and "Zstruct" in s[0])
        elif name == "many":
            for i in range(1, 13):
                send(run, "p")
                request(root, run, i, "p" * i)
                respond(root, i, result=[symbol("p" * i, 5)])
                stable(run, c)
            select(run, "sample.rs", "6:4")
        elif name == "reload":
            keys(run, ["Escape"])
            dismissed(run)
            src = root / PLUGIN.name
            src.write_text("invalid lua =")
            expect(run, "plugin-reload lsp_symbols", "Plugin load failed")
            begin(root, run, 1)
            respond(root, 1, result=[GOAL])
            stable(run, c)
            keys(run, ["Escape"])
            dismissed(run)
            src.write_bytes(PLUGIN.read_bytes())
            expect(run, "plugin-reload lsp_symbols", "Loaded lsp_symbols")
            begin(root, run, 2)
            respond(root, 2, result=[GOAL])
            stable(run, c)
            select(run)
            expect(run, "plugin-unload lsp_symbols", "Unloaded lsp_symbols")
            expect(run, "plugin-load lsp_symbols.lua", "Plugin load failed")
        elif name == "immediate":
            send(run, "pri")
            wait(run, lambda s: any("›" in r and "print_it" in r for r in s))
            select(run)
        elif name == "resize":
            run("resize-window", "-t", "pilot", "-x", "72", "-y", "19")
            wait(run, lambda s: len(s) == 19 and showing(s))
            keys(run, ["Down"])
            select(run)
        else:
            send(run, "pr")
            if name == "cancel-query":
                keys(run, ["Escape"])
                dismissed(run)
                time.sleep(0.2)
                require(not (root / "request-1").exists(), "query timer survived")
                unchanged(run)
                return
            req = request(root, run, 1, "pr")
            if name == "cancel-result":
                keys(run, ["Escape"])
                wait(run, lambda s: not showing(s) and (root / f"cancel-{req['id']}").exists())
                respond(root, 1, result=[GOAL])
                unchanged(run)
                return
            if name in ("backspace", "empty", "repeat"):
                keys(run, ["Backspace"] * (2 if name != "backspace" else 1))
                query = "" if name != "backspace" else "p"
                request(root, run, 2, query)
                idx = 2
                if name == "repeat":
                    send(run, "pr")
                    request(root, run, 3, "pr")
                    idx = 3
                respond(root, idx, result=[GOAL])
                stable(run, c)
                respond(root, 1, result=[symbol("prior", 5)])
                time.sleep(0.12)
                select(run)
            else:
                send(run, "i")
                respond(root, 1, result=[symbol("prior", 5)])
                request(root, run, 2, "pri")
                require("prior" not in str(rows(run)), "accepted stale response in debounce")
                respond(root, 2, result=[GOAL])
                stable(run, c)
                select(run)


def check(exe, vm, name):
    if name in RELAY:
        relay(exe, vm, name)
    elif name in STALE:
        stale(exe, vm, name)
    elif name == "preview":
        preview(exe, vm)
    else:
        scoped(exe, vm, name)
    return name


def scoped(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        c = case(name)
        cfg, server, args = install(root, c, vm)
        files = list(c["files"])
        if name == "permissions":
            for flags in [
                args[:2] + args[4:],
                args + args[2:4],
                args + args[4:6],
                args[2:],
                args[:4] + ["--grant-workspace-symbols", "../bad/Run"],
                args[:4] + ["--grant-workspace-symbols", "lsp_symbols"],
            ]:
                trial = subprocess.run(
                    [exe, *flags],
                    cwd=root,
                    env=environment(root),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=5,
                )
                require(
                    trial.returncode != 0 and b"Red K1:" in trial.stderr + trial.stdout,
                    "grant accepted",
                )
            return
        if name == "unsupported":
            (root / "unsupported").touch()
        if name == "no-server":
            args = args[:-2]
        if name == "wrong-command":
            args[5] = "lsp_symbols/Other"
        if name == "document-only":
            args[4:6] = ["--grant-symbols", "lsp_symbols/LspDocumentSymbols"]
        if name == "workspace-only":
            args[4:6] = ["--grant-workspace", "lsp_symbols/" + COMMAND]
        if name == "scope":
            (root / PLUGIN.name).write_text("""local r=require('red')
r.command{name="LspWorkspaceSymbols",run=function(ctx)
 local _,doc=ctx.documents.snapshot()
 local _,info=ctx.editor.info()
 local _,err=ctx.editor.open_location{path="other.rs",line=1,column=3,column_encoding="utf-16"}
 assert(not ctx.snapshot.viewport() and not ctx.snapshot.windows())
 ctx.ui.message(doc and info and err and 'denied' or 'leaked')
end}""")
        if name == "both":
            args += ["--grant-symbols", "lsp_symbols/LspDocumentSymbols"]
        if name == "late-file":
            files = ["sample.rs"]
        if name == "outside":
            folder = root / "project"
            folder.mkdir()
            (folder / "sample.rs").write_text(FILES["sample.rs"])
            args += ["--root", "project"]
            files = ["project/sample.rs", "other.rs"]
        with launch(exe, root, args + files, settings=cfg) as run:
            start(run)
            if name == "workspace-only":
                wait(run, lambda s: "Plugin load failed" in s[-1])
                require(not (root / "request-0").exists(), "workspace grant leaked")
                quit_editor(run)
                return
            wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
            if name in ("wrong-command", "document-only"):
                command(run, COMMAND)
                fail(run)
                require(not (root / "request-0").exists(), "unauthorized LSP")
            elif name == "scope":
                expect(run, COMMAND, "denied")
            elif name in ("outside", "late-file"):
                if name == "late-file":
                    command(run, "e other.rs")
                    wait(run, lambda s: "other.rs" in s[-2])
                    command(run, "bp")
                    wait(run, lambda s: "sample.rs" in s[-2])
                view = first(root, run, c, [GOAL])
                require(view["count"] == 0 and not view["items"], "foreign selection")
                keys(run, ["Escape"])
                dismissed(run)
            elif name == "both":
                first(root, run, c, [GOAL])
                select(run)
            elif name in ("no-server", "unsupported"):
                command(run, COMMAND)
                wait(
                    run,
                    lambda s: showing(s)
                    and any("Workspace symbols unavailable" in line for line in s),
                )
                require(not (root / "request-0").exists(), "unsupported call")
                keys(run, ["Escape"])
                dismissed(run)
            else:
                begin(root, run)
                if name == "failure":
                    respond(root, error=dict(code=-32603, message="internal SECRET"))
                if name == "invalid-result":
                    respond(root, result=dict(bad=1))
                if name == "surrogate":
                    respond(root, result=[symbol("broken", 3, 4, "other.rs")])
                if name == "control":
                    respond(root, result=[symbol("\x1b[2J", 5)])
                if name == "disconnect":
                    respond(root, exit=True)
                if name == "stray":
                    respond(root, result=[GOAL], stray=[ALPHA])
                if name == "foreign-only":
                    respond(
                        root,
                        result=[
                            dict(
                                GOAL,
                                location=dict(
                                    uri="https://example.invalid/test.rs",
                                    range=GOAL["location"]["range"],
                                ),
                            )
                        ],
                    )
                if name in ("stray", "foreign-only"):
                    view = stable(run, c)
                    require(view["count"] == int(name == "stray"), "wrong result")
                else:
                    screen = wait(
                        run,
                        lambda s: showing(s)
                        and any("Workspace symbols unavailable" in r for r in s),
                    )
                    require("SECRET" not in str(screen), "server error escaped")
                if name != "disconnect":
                    send(run, "pr")
                    request(root, run, 1, "pr")
                    respond(root, 1, result=[GOAL])
                    stable(run, c)
                    select(run)
                else:
                    keys(run, ["Escape"])
                    dismissed(run)
            quit_editor(run)
        for path, body in c["files"].items():
            require((root / path).read_bytes() == body.encode(), "implicit write")


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/workspace-symbols/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
            start(run)
            wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
            command(run, COMMAND)
            wait(
                run,
                lambda s: showing(s) and any("distance" in r and "geometry.rs:" in r for r in s),
            )
            send(run, "distance")
            wait(
                run, lambda s: any("›" in r and "distance" in r and "geometry.rs:" in r for r in s)
            )
            select(run, "geometry.rs", "10:8")
            quit_editor(run)


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    results = {}
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "workspace isolation and lifecycle checks passed", flush=True)
    verify(receipt)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
