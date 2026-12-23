"""Native document symbol permissions, cancellation, freshness and terminal probes."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_y import (
    ROOT,
    WORK,
    PLUGIN,
    fixed,
    install,
    ready,
    launch,
    start,
    send,
    command,
    wait,
    rows,
    keys,
    showing,
    respond,
    end,
    invoke,
)
from cases_y import DOC, case, symbol, functions, span, flat
from verify_y import host, verify, require
from verify_g import expect, dismissed
from terminal import environment

OUTLINE = "LspDocumentSymbols"
PENDING = [
    "escape",
    "edit",
    "undo",
    "switch",
    "return",
    "reload-file",
    "unload",
    "timeout",
    "disconnect",
]
INELIGIBLE = ["missing-grant", "other-command", "no-server", "unsupported", "malformed-config"]
MALFORMED = [
    "foreign",
    "line",
    "surrogate",
    "kind",
    "shape",
    "missing-name",
    "control",
    "too-many",
    "server-error",
]
ALL = [
    *PENDING,
    *INELIGIBLE,
    *MALFORMED,
    "retry",
    "stray",
    "reload",
    "preview",
    "permissions",
    "limit",
    "movement",
    "dirty",
    "same-label",
    "no-choice",
    "forged-target",
    "wrong-target",
    "forged-preview",
    "scope",
]

# No command may turn its symbol permission into general navigation.
ATTACK = """local red=require('red')
local goal={path="sample.rs",line=6,column=3,column_encoding="utf-16"}
local function jump()
 local _,err=red.editor.open_location(goal)
 red.ui.message(err and 'rejected' or 'moved')
end
red.command{name="LspDocumentSymbols",run=function(ctx)
 red.lsp.document_symbols(function(res)
  assert(res.ok)
  local s=res.symbols[1]
  local loc=s.selection_range.start
  local row={id="symbol:Function:sample.rs:5:3:alpha",label="alpha",kind=s.kind_name,
    detail="6:4",data={symbol=s,tree=true},
    preview={path=s.file,line=loc.line,column=loc.character}}
  ACTION
 end)
end}
"""
PICK = """red.ui.open_picker("Document Symbols",{row},{status="1 symbols",item_layout="label_first"},
   {selected=jump,cancelled=jump})"""


def stage_attack(source, name):
    if name == "scope":
        source.write_text("""local red=require('red')
red.command{name="LspDocumentSymbols",run=function(ctx)
  assert(not ctx.snapshot.viewport() and not ctx.snapshot.windows())
  local doc,err=ctx.documents.snapshot()
  local info,err2=ctx.editor.info()
  ctx.ui.message((err and err2) and "denied" or "granted")
end}""")
        return
    body = PICK
    if name == "forged-target":
        body = "jump()"
    if name == "forged-preview":
        body = "row.preview.path='other.rs';" + body
    source.write_text(ATTACK.replace("ACTION", body))


def ensure_no_picker(run, file="sample.rs", pos="1:1"):
    time.sleep(0.12)
    screen = rows(run)
    require(
        not showing(screen) and file in screen[-2] and screen[-2].rstrip().endswith(" " + pos),
        f"unexpected navigation {screen[-2:]}",
    )


def request(run, root, index=0):
    command(run, OUTLINE)
    wait(run, lambda s: (root / f"request-{index}").exists())


def choose(run, root, index=0):
    respond(root, index, result=functions())
    request(run, root, index)
    wait(run, showing)
    keys(run, ["Down", "Enter"])
    wait(run, lambda s: "7:4" in s[-2] and not showing(s))


def pending(run, root, name):
    request(run, root)
    file = "sample.rs"
    pos = "1:1"
    if name == "escape":
        keys(run, ["Escape"])
    elif name in ("edit", "undo"):
        send(run, "iZ<Esc>")
        wait(run, lambda s: "[+]" in s[-2] and "Zstruct" in s[0])
        if name == "undo":
            send(run, "u")
            wait(run, lambda s: "[+]" not in s[-2])
    elif name in ("switch", "return"):
        command(run, "bn")
        wait(run, lambda s: "other.rs" in s[-2])
        file = "other.rs"
        if name == "return":
            command(run, "bp")
            file = "sample.rs"
            wait(run, lambda s: file in s[-2])
    elif name == "reload-file":
        command(run, "e!")
        wait(run, lambda s: not s[-1].startswith(":"))
    elif name == "unload":
        expect(run, "plugin-unload lsp_symbols", "Unloaded lsp_symbols")
    elif name == "timeout":
        wait(run, lambda s: "timed out" in s[-1])
    elif name == "disconnect":
        respond(root, exit=True)
        wait(run, lambda s: "unavailable" in s[-1].lower() or "disconnected" in s[-1].lower())
        ensure_no_picker(run)
        return
    if name in ("escape", "timeout"):
        wait(run, lambda s: (root / "cancel").exists())
        req = json.loads((root / "request-0").read_bytes())
        require(json.loads((root / "cancel").read_bytes()) == req["id"], "wrong cancellation id")
    respond(root, result=functions())
    wait(run, lambda s: (root / "sent-0").exists())
    ensure_no_picker(run, file, pos)
    if name not in ("unload", "edit"):
        if file == "other.rs":
            command(run, "bp")
            wait(run, lambda s: "sample.rs" in s[-2])
        choose(run, root, 1)


def malformed(run, root, name):
    if name == "server-error":
        respond(root, error=dict(code=-32603, message="Unavailable"))
    else:
        value = functions()
        if name == "shape":
            value = {"items": []}
        elif name == "foreign":
            value = [flat("old", 0, 0)]
        elif name == "line":
            value = [symbol("past", 50, 0)]
        elif name == "surrogate":
            value = [symbol("half", 8, 4)]
        elif name == "kind":
            value[1]["kind"] = 27
        elif name == "missing-name":
            del value[1]["name"]
        elif name == "control":
            value[1]["name"] = "\x1b[2J"
        elif name == "too-many":
            value = [symbol(str(i), 5, 3) for i in range(65)]
        if name == "foreign":
            value[0]["location"]["uri"] = (root / "other.rs").as_uri()
        respond(root, result=value)
    request(run, root)
    wait(run, lambda s: "Document symbols unavailable" in s[-1])
    ensure_no_picker(run)
    choose(run, root, 1)


def permissions(exe, vm, root):
    flags = ["--plugin-host", str(vm), "--grant-symbols", "lsp_symbols/" + OUTLINE]
    plugin = ["--plugin", PLUGIN.name]
    for args in [
        flags,
        flags + plugin + plugin,
        flags + plugin + flags[2:],
        flags[2:] + plugin,
        flags + ["--plugin-dir", "."],
        flags[:-1] + ["../bad/Read"],
        flags[:-1] + ["lsp_symbols"],
    ]:
        p = subprocess.run(
            [exe, *args],
            cwd=root,
            env=environment(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
        )
        require(p.returncode != 0 and b"Red K1:" in p.stderr + p.stdout, "invalid grant")


def preview(exe, vm, root):
    demo = runpy.run_path(str(ROOT / "examples/symbols/preview.py"))
    demo["prepare"](root)
    before = (root / "sample.rs").read_bytes()
    with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
        start(run)
        wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
        command(run, OUTLINE)
        wait(run, lambda s: showing(s) and "distance" in "\n".join(s))
        send(run, "distance")
        wait(run, lambda s: any("›" in r and "╴" in r and "distance" in r for r in s))
        keys(run, ["Enter"])
        wait(run, lambda s: not showing(s) and "15:4" in s[-2])
        end(run)
    require((root / "sample.rs").read_bytes() == before, "preview write")


def exercise(exe, vm, root, name):
    if name == "permissions":
        return permissions(exe, vm, root)
    if name == "preview":
        return preview(exe, vm, root)
    cfg, server, args = install(root, case(name), vm)
    src = root / PLUGIN.name
    (root / "other.rs").write_text("fn other() {}\n")
    if name == "missing-grant":
        del args[4:6]
    if name == "other-command":
        args[5] = "lsp_symbols/Other"
    if name == "no-server":
        del args[-2:]
    if name == "unsupported":
        (root / "unsupported").touch()
    if name == "malformed-config":
        (root / "bad.toml").write_text("[plugin_config.lsp_symbols.icons]\nenabled=3\n")
        trial = subprocess.run(
            [exe, *args, "--config", "bad.toml", "--check-config"],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=5,
        )
        require(trial.returncode != 0, "accepted bad icon config")
        return
    if name in ("scope", "no-choice", "forged-target", "wrong-target", "forged-preview"):
        stage_attack(src, name)
    with launch(exe, root, args + ["sample.rs", "other.rs"], settings=cfg) as run:
        start(run)
        if name == "missing-grant":
            wait(run, lambda s: "Plugin load failed" in s[-1])
            require(not (root / "request-0").exists(), "ungranted symbol call")
            end(run)
            return
        if name == "no-server":
            wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
        else:
            ready(root, run, vm)
        if name in PENDING:
            pending(run, root, name)
        elif name in MALFORMED:
            malformed(run, root, name)
        elif name in INELIGIBLE:
            result = invoke(run, OUTLINE)
            require(
                "Document symbols unavailable" in result and not (root / "request-0").exists(),
                f"unauthorized or unavailable {result}",
            )
        elif name == "scope":
            expect(run, OUTLINE, "denied")
        elif name == "limit":
            respond(root, result=[symbol(f"label{i:02d}", 5, 3) for i in range(64)])
            request(run, root)
            wait(run, showing)
            send(run, "label63")
            wait(run, lambda s: any("›" in r and "╴" in r and "label63" in r for r in s))
            keys(run, ["Enter"])
            wait(run, lambda s: "6:4" in s[-2] and not showing(s))
        elif name == "dirty":
            send(run, "iZ<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
            choose(run, root)
            require("[+]" in rows(run)[-2] and "Zstruct" in rows(run)[0], "lost unsaved text")
        elif name == "same-label":
            respond(root, result=[symbol("same", 5, 3), symbol("same", 6, 3)])
            request(run, root)
            wait(run, showing)
            keys(run, ["Down", "Enter"])
            wait(run, lambda s: "7:4" in s[-2])
        elif name == "movement":
            request(run, root)
            send(run, "j")
            wait(run, lambda s: "2:1" in s[-2])
            respond(root, result=functions())
            wait(run, lambda s: (root / "sent-0").exists())
            time.sleep(0.15)
            if showing(rows(run)):
                keys(run, ["Escape"])
                dismissed(run)
            ensure_no_picker(run, pos="2:1")
        elif name == "reload":
            src.write_text("invalid lua =")
            expect(run, "plugin-reload lsp_symbols", "Plugin load failed")
            choose(run, root)
            src.write_bytes(PLUGIN.read_bytes())
            expect(run, "plugin-reload lsp_symbols", "Loaded lsp_symbols")
            choose(run, root, 1)
            expect(run, "plugin-unload lsp_symbols", "Unloaded lsp_symbols")
            expect(run, "plugin-load " + PLUGIN.name, "Plugin load failed")
        elif name == "stray":
            respond(root, result=functions(), stray=[symbol("wrong", 0, 0)])
            request(run, root)
            wait(run, lambda s: showing(s) and any("╴" in r and "alpha" in r for r in s))
            keys(run, ["Escape"])
            dismissed(run)
        elif name == "retry":
            request(run, root)
            respond(root, result=None)
            wait(run, lambda s: "No document symbols found" in s[-1])
            choose(run, root, 1)
        else:
            respond(root, result=functions()[:1])
            request(run, root)
            if name in ("no-choice", "wrong-target"):
                wait(run, showing)
                keys(run, ["Escape" if name == "no-choice" else "Enter"])
            wait(
                run, lambda s: any(t in s[-1] for t in ["rejected", "failed", "denied", "Invalid"])
            )
            ensure_no_picker(run)
        end(run)
    require(
        (root / "sample.rs").read_text() == DOC
        and (root / "other.rs").read_text() == "fn other() {}\n",
        "unexpected file write",
    )


def check(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        exercise(exe, vm, Path(directory), name)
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
        print(mode, len(ALL), "document symbol lifecycle probes passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
