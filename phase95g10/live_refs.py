"""Run the reference picker through terminal, worker and server boundaries."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_refs import (
    ROOT,
    HERE,
    WORK,
    PLUGIN,
    COMMAND,
    install,
    launch,
    start,
    rows,
    wait,
    showing,
    opened,
    stable,
    keys,
    send,
    command,
    respond,
    request,
    progress,
    end,
)
from cases_refs import case, location, base, FILES
from verify_refs import fixed, host, require, verify
from verify_g import expect, dismissed
from terminal import environment

CORRUPT = [
    "search-path",
    "uri",
    "item-id",
    "position",
    "label",
    "kind",
    "metadata",
    "timer",
    "count",
    "seq",
    "handle",
    "id",
    "call",
    "request",
    "offset",
    "busy",
    "forced-jump",
    "no-jump",
    "extra-finish",
    "forged-target",
    "forged-auto",
]
RELAY = [*CORRUPT, "hold-jump", "hold", "batch", "die", "orphan", "visibility"]
SCOPED = [
    "permissions",
    "no-server",
    "unsupported",
    "wrong-command",
    "document-only",
    "search-only",
    "outside",
    "late-file",
    "scope",
    "combined",
]
SERVICE = [
    "cancel",
    "disconnect",
    "failure",
    "surrogate",
    "bad-end",
    "foreign",
    "wrong-shape",
    "stray",
    "wait-cancel",
    "progress-retry",
    "progress-timeout",
    "progress-failure",
    "spinner",
    "reload",
    "swap",
    "dirty-source",
    "dirty-target",
    "resize",
    "filter-pending",
    "batch-query",
    "limit",
    "batch-empty",
]
ALL = [*RELAY, *SCOPED, *SERVICE, "preview"]
GOAL = location(1, 3, "other.rs")
ALPHA = location(5)
INITIAL = case("probe", base())


def correct(s, file="sample.rs", pos="1:1"):
    return not showing(s) and file in s[-2] and s[-2].rstrip().endswith(" " + pos)


def unchanged(run):
    time.sleep(0.15)
    s = rows(run)
    require(correct(s) and "[+]" not in s[-2], f"unexpected navigation {s[-2:]}")


def begin(root, run, index=0):
    command(run, COMMAND)
    return request(root, run, index)


def select(run, file="other.rs", pos="2:4"):
    keys(run, ["Enter"])
    wait(run, lambda s: correct(s, file, pos))


def failure(run):
    wait(run, lambda s: not showing(s) and ("failed" in s[-1].lower() or "denied" in s[-1].lower()))
    unchanged(run)


def caught(run):
    s = wait(run, lambda s: correct(s) and "References unavailable:" in s[-1])
    require("SECRET" not in str(s), "raw server error")


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        gate = Path(tmp)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_refs.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))
        with opened(exe, INITIAL, peer) as (root, run):
            begin(root, run)
            items = base()
            if name == "batch":
                items *= 32
            if name == "forced-jump":
                items = []
            if name in ("extra-finish", "hold-jump", "no-jump", "forged-auto"):
                items = [ALPHA]
            if name == "visibility":
                (root / "private.rs").write_text("secret content")
                items.insert(0, location(0, 0, "private.rs"))
            respond(root, result=items)
            if name in ("hold", "batch", "hold-jump"):
                wait(run, lambda s: (gate / "waiting").exists() and showing(s))
                keys(run, ["Escape"])
                time.sleep(0.08)
                (gate / "release").touch()
                wait(run, lambda s: not showing(s))
                unchanged(run)
                require(not (gate / "target").exists(), "cancelled callback requested a jump")
            elif name == "visibility":
                view = stable(run, INITIAL)
                trace = (gate / "trace").read_text()
                require(
                    view["count"] == 3
                    and all(
                        k not in trace for k in ("private.rs", "secret content", "struct Widget")
                    ),
                    "ungranted content reached worker",
                )
                keys(run, ["Down"])
                select(run)
            else:
                if name in ("forged-target", "orphan"):
                    stable(run, INITIAL)
                    keys(run, ["Enter"])
                    wait(run, lambda s: (gate / "target").exists() and not showing(s))
                    unchanged(run)
                    if name == "forged-target":
                        # The guest ignores the return from open_location.
                        # Check the actual denied call and the cursor.
                        reply = json.loads((gate / "trace").read_text().splitlines()[-1])
                        require(
                            reply["call"] == 2
                            and reply["response"]
                            == dict(ok=False, error="References access denied"),
                            "forged destination was not rejected",
                        )
                    return
                failure(run)
                if name != "forged-auto":
                    require(not (gate / "target").exists(), "invalid row authorized a selection")


def scoped(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        cfg, server, args = install(root, INITIAL, vm)
        files = list(FILES)
        if name == "permissions":
            for flags in (
                args[:2] + args[4:],
                args + args[2:4],
                args + args[4:6],
                args[2:],
                args[:4] + ["--grant-references", "../bad/Run"],
                args[:4] + ["--grant-references", "lsp_symbols"],
            ):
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
                    "invalid grant accepted",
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
        if name == "search-only":
            args[4:6] = ["--grant-workspace-symbols", "lsp_symbols/LspWorkspaceSymbols"]
        if name == "scope":
            (root / PLUGIN.name).write_text("""local r=require('red')
r.command{name="LspReferences",run=function(ctx)
 local _,doc=ctx.documents.snapshot()
 local _,info=ctx.editor.info()
 local _,err=ctx.editor.open_location{path="other.rs",line=1,column=3,column_encoding="utf-16"}
 assert(not ctx.snapshot.viewport() and not ctx.snapshot.windows())
 ctx.ui.message(doc and info and err and 'denied' or 'leaked')
end}""")
        if name == "combined":
            args += [
                "--grant-symbols",
                "lsp_symbols/LspDocumentSymbols",
                "--grant-workspace-symbols",
                "lsp_symbols/LspWorkspaceSymbols",
            ]
        if name == "late-file":
            files = ["sample.rs"]
        if name == "outside":
            (root / "project").mkdir()
            (root / "project/sample.rs").write_text(FILES["sample.rs"])
            args += ["--root", "project"]
            files = ["project/sample.rs", "other.rs"]
        with launch(exe, root, args + files, settings=cfg) as run:
            start(run)
            wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
            if name in (
                "wrong-command",
                "document-only",
                "search-only",
                "no-server",
                "unsupported",
            ):
                command(run, COMMAND)
                if name in ("no-server", "unsupported"):
                    caught(run)
                else:
                    failure(run)
                require(not (root / "request-0").exists(), "unexpected request")
            elif name == "scope":
                expect(run, COMMAND, "denied")
                unchanged(run)
            elif name in ("outside", "late-file"):
                if name == "late-file":
                    command(run, "e other.rs")
                    wait(run, lambda s: correct(s, "other.rs"))
                    command(run, "bp")
                    wait(run, correct)
                command(run, COMMAND)
                request(root, run, file=files[0])
                respond(root, result=[GOAL])
                wait(run, lambda s: correct(s) and "No references found" in s[-1])
            else:
                begin(root, run)
                respond(root, result=[GOAL])
                wait(run, lambda s: correct(s, "other.rs", "2:4"))
                command(run, COMMAND)
                request(root, run, 1, "other.rs")
                respond(root, 1, result=[ALPHA])
                wait(run, lambda s: correct(s, "sample.rs", "6:4"))
            end(run)
        for f, text in FILES.items():
            require((root / f).read_bytes() == text.encode(), "implicit write")


def service(exe, vm, name):
    with opened(exe, INITIAL, vm) as (root, run):
        if name == "wait-cancel":
            progress(root, run, 0, ("build", "report"))
            command(run, COMMAND)
            wait(run, lambda s: any("Waiting for language server..." in r for r in s))
            keys(run, ["Escape"])
            dismissed(run)
            progress(root, run, 1, ("build", "end"))
            unchanged(run)
            require(not (root / "request-0").exists(), "cancelled wait resumed")
        if name == "dirty-target":
            command(run, "bn")
            wait(run, lambda s: correct(s, "other.rs"))
            send(run, "iZ<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
            command(run, "bp")
            wait(run, correct)
        if name == "dirty-source":
            send(run, "iZ<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        req = begin(root, run)
        if name == "cancel":
            keys(run, ["Escape"])
            wait(run, lambda s: not showing(s) and (root / f"cancel-{req['id']}").exists())
            respond(root, result=[GOAL])
            unchanged(run)
            return
        if name == "spinner":
            sign = lambda s: next(r for r in s if "Fetching references..." in r)
            first = sign(rows(run))
            wait(run, lambda s: sign(s) != first)
        if name in ("progress-retry", "progress-timeout", "progress-failure"):
            progress(root, run, 0, (7, "begin"), ("index", "report"))
            if name == "progress-retry":
                respond(root, result=[location(0)])
            if name == "progress-failure":
                respond(root, error=dict(code=-32001, message="SECRET failed"))
                caught(run)
                return
            wait(run, lambda s: any("Waiting for language server..." in r for r in s))
            if name == "progress-timeout":
                wait(run, lambda s: (root / f"cancel-{req['id']}").exists())
            progress(root, run, 1, (7, "end"))
            require(not (root / "request-1").exists(), "premature retry")
            progress(root, run, 2, ("index", "end"))
            again = request(root, run, 1)
            require(
                again["id"] != req["id"] and again["params"] == req["params"], "incorrect retry"
            )
            if name == "progress-timeout":
                respond(root, result=[ALPHA])
                time.sleep(0.14)
                require(showing(rows(run)), "late reply hijacked retry")
            respond(root, 1, result=[GOAL])
            wait(run, lambda s: correct(s, "other.rs", "2:4"))
            return
        if name == "foreign":
            respond(
                root,
                result=[
                    location(1, file="hidden.rs"),
                    dict(uri="https://example.invalid/", range=ALPHA["range"]),
                ],
            )
            wait(run, lambda s: correct(s) and "No references found" in s[-1])
            return
        if name in ("failure", "disconnect", "surrogate", "bad-end", "wrong-shape"):
            if name == "failure":
                respond(root, error=dict(code=-32001, message="SECRET path"))
            if name == "disconnect":
                respond(root, exit=True)
            if name == "surrogate":
                respond(root, result=[GOAL, location(8, 4)])
            if name == "bad-end":
                respond(root, result=[GOAL, location(5, last=2)])
            if name == "wrong-shape":
                respond(root, result={"secret": "SECRET"})
            caught(run)
            if name != "disconnect":
                begin(root, run, 1)
                respond(root, 1, result=[GOAL])
                wait(run, lambda s: correct(s, "other.rs", "2:4"))
            return
        if name == "reload":
            keys(run, ["Escape"])
            dismissed(run)
            src = root / PLUGIN.name
            src.write_text("invalid lua =")
            expect(run, "plugin-reload lsp_symbols", "Plugin load failed")
            begin(root, run, 1)
            respond(root, 1, result=base())
            stable(run, INITIAL)
            keys(run, ["Escape"])
            dismissed(run)
            src.write_bytes(PLUGIN.read_bytes())
            expect(run, "plugin-reload lsp_symbols", "Loaded lsp_symbols")
            begin(root, run, 2)
            respond(root, 2, result=[GOAL])
            wait(run, lambda s: correct(s, "other.rs", "2:4"))
            expect(run, "plugin-unload lsp_symbols", "Unloaded lsp_symbols")
            expect(run, "plugin-load lsp_symbols.lua", "Plugin load failed")
            return
        if name == "swap":
            p = root / "other.rs"
            p.rename(root / "original")
            secret = root / "outside"
            secret.write_text("SECRET")
            p.symlink_to(secret)
            respond(root, result=[GOAL, ALPHA])
            require(
                stable(run, INITIAL)["preview"] and "SECRET" not in str(rows(run)),
                "preview followed link",
            )
            select(run)
            require(
                "fn print_it" in rows(run)[1] and secret.read_text() == "SECRET",
                "jump followed link",
            )
            p.unlink()
            (root / "original").rename(p)
            return
        if name == "batch-empty":
            respond(root, result=[location(0)] * 65)
            wait(run, lambda s: showing(s) and any("0 references" in r for r in s))
            keys(run, ["Escape"])
            dismissed(run)
            unchanged(run)
            return
        if name == "limit":
            respond(root, result=[GOAL] * 4097)
            wait(
                run, lambda s: showing(s) and any("first 4096 of 4097" in r for r in s), seconds=15
            )
            select(run)
            return
        filtered = name in ("filter-pending", "batch-query")
        if filtered:
            send(run, "other")
        data = base() * 64 if name == "batch-query" else base()
        if name == "stray":
            respond(root, result=data, stray=[GOAL])
        else:
            respond(root, result=data)
        view = stable(run, INITIAL)
        require(view["count"] == len(data), "wrong count")
        if name == "resize":
            run("resize-window", "-t", "pilot", "-x", "72", "-y", "19")
            wait(run, lambda s: len(s) == 19 and showing(s))
        if not filtered:
            keys(run, ["Down"])
        select(run)
        if name == "dirty-target":
            s = rows(run)
            require("[+]" in s[-2] and "Zstruct" in s[0], "dirty target lost")
        if name == "dirty-source":
            command(run, "bp")
            wait(run, lambda s: "[+]" in s[-2] and "Zstruct" in s[0])
        require(not (root / "request-1").exists(), "unexpected second request")


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/references/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
            start(run)
            wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
            send(run, "w")
            command(run, COMMAND)
            wait(run, lambda s: showing(s) and any("3 references" in r for r in s))
            send(run, "geometry")
            wait(run, lambda s: any("›" in r and "geometry.rs:1:12" in r for r in s))
            keys(run, ["Down"])
            select(run, "geometry.rs", "4:18")
            require("let height = distance" in rows(run)[3], "wrong destination")
            end(run)


def check(exe, vm, name):
    try:
        if name in RELAY:
            relay(exe, vm, name)
        elif name in SCOPED:
            scoped(exe, vm, name)
        elif name in SERVICE:
            service(exe, vm, name)
        else:
            require(name == "preview", "unknown check")
            preview(exe, vm)
    except Exception as exc:
        raise RuntimeError(name) from exc
    return name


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
        print(m, len(results[m]), "reference isolation and lifecycle checks passed", flush=True)
    verify(receipt)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
