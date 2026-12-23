"""Native lifecycle, privacy, ordering and corrupted worker probes."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import runpy
import sys
import subprocess
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_chain import (
    WORK,
    HERE,
    ROOT,
    PLUGIN,
    opened,
    launch,
    install,
    command,
    wait,
    rows,
    keys,
    send,
    end,
    start,
    request,
    respond,
    pair,
    stable,
)
from cases_chain import PATH, DOC, case, sym, tree, region
from verify_chain import fixed, verify, host, require
from verify_g import expect
from terminal import environment

BAD_REQUEST = ["doc", "buffer", "revision", "duplicate", "replay", "bad-id", "foreign", "ungranted"]
BAD_CALL = ["wrong-call", "wrong-owner", "negative", "invalid", "bad-parent", "extra", "huge"]
BAD_TRAIL = [
    "document",
    "window",
    "action",
    "spoof",
    "control",
    "bidi",
    "empty-id",
    "oversize",
    "missing",
    "inactive",
    "duplicate-label",
    "wrong-type",
    "service",
    "dead",
    "orphan",
]
RELAY = [
    *BAD_REQUEST,
    *BAD_CALL,
    *BAD_TRAIL,
    "cycle",
    "retire",
    "hold",
    "hold-switch",
    "hold-edit",
    "hold-helper",
    "late-ready",
    "metadata",
]
SCOPED = [
    "permissions",
    "file-only",
    "provider-missing",
    "off",
    "disabled",
    "outside",
    "scratch",
    "bad-settings",
    "no-server",
    "preview",
    "coexist",
    "unregistered",
    "with-picker",
]
BAD = [
    "surrogate",
    "invalid-end",
    "foreign-uri",
    "control-text",
    "wrong-shape",
    "bad-kind",
    "deep",
    "oversize-name",
    "error",
    "stray",
]
CHANGES = [
    "late",
    "refresh",
    "move-pending",
    "rapid",
    "resize",
    "cancel-edit",
    "cancel-switch",
    "unload",
    "reload",
    "replace-failure",
    "timeout",
    "disconnect",
    "empty",
    "many",
    "limit",
    "same-position",
    "cached",
    "debounce",
]
ALL = [*RELAY, *SCOPED, *BAD, *CHANGES]
ONE = case("probe")
OTHER = "src/other.rs"
TWO = dict(ONE, files={PATH: DOC, OTHER: DOC})
BASE = "src   paint.rs"


def shown(run, label=" paint"):
    return wait(run, lambda s: label in s[0])


def absent(run, label, delay=0.16):
    time.sleep(delay)
    require(label not in rows(run)[0], "unexpected " + label + " in " + rows(run)[0])


def cancel(root, run, msg):
    wait(run, lambda s: (root / f"cancel-{msg['id']}").is_file())


def initial(root, run, c=ONE):
    a, b = pair(root, run, c)
    require(b["id"] > a["id"], "request IDs")
    cancel(root, run, a)
    wait(run, lambda s: s[0] == BASE)
    return b


def paint(root, run):
    initial(root, run)
    respond(root, 1, result=tree())
    shown(run)


def failed(run):
    s = wait(run, lambda s: "failed" in s[-1].lower())
    require("mod paint" in s[0] and s[-2].endswith(" 1:1"), "bar retained after failure")


@contextmanager
def session(exe, vm, c=ONE, modify=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, c, vm)
        if modify:
            modify(root, args)
        with launch(exe, root, args + list(c["files"]), settings=cfg) as run:
            start(run)
            yield root, run
            end(run)
        for file, body in c["files"].items():
            require((root / file).read_bytes() == body.encode(), "implicit edit")


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        gate = Path(d)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_chain.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))

        def setup(root, flags):
            if name == "ungranted":
                del flags[6:8]

        with session(exe, peer, TWO, setup) as (root, run):
            if name in BAD_REQUEST:
                failed(run)
                require(not (root / "request-0").exists(), "invalid request reached server")
                return
            if name == "late-ready":
                wait(run, lambda s: (gate / "waiting").exists())
                command(run, "bn")
                wait(run, lambda s: "other.rs" in s[-2])
                (gate / "release").touch()
                request(root, run, 0, OTHER)
                respond(root, 0, result=[sym("correct")])
                shown(run, "correct")
                return
            initial(root, run, TWO)
            node = sym("anchor", kind=2)
            if name == "metadata":
                node["data"] = dict(private="SECRET")
                node["command"] = dict(command="EXEC", title="forbidden")
            respond(root, 1, result=[node])
            if name in ("orphan", "dead"):
                # A process can be reaped before the protocol reader sees
                # its EOF. Either path must revoke the bar and its grant.
                wait(run, lambda s: "mod paint" in s[0] and s[-2].endswith(" 1:1"))
                send(run, "j")
                wait(run, lambda s: "mod paint" in s[0] and s[-2].endswith(" 2:1"))
                absent(run, "anchor")
                return
            if name in BAD_TRAIL + BAD_CALL:
                failed(run)
                return
            if name == "cycle":
                shown(run, "anchor")
                return
            if name == "metadata":
                shown(run, "anchor")
                trace = (gate / "trace").read_text()
                require(
                    "SECRET" not in trace and "EXEC" not in trace and "work();" not in trace,
                    "leaked metadata",
                )
                return
            wait(run, lambda s: (gate / "waiting").exists())
            if name == "retire":
                shown(run, "anchor")
                (gate / "release").touch()
                wait(run, lambda s: "mod paint" in s[0])
                return
            if name == "hold-switch":
                command(run, "bn")
                wait(run, lambda s: "other.rs" in s[-2])
            elif name == "hold-edit":
                send(run, "iZ<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
            else:
                send(run, "8j")
                wait(run, lambda s: s[-2].endswith(" 9:1"))
            (gate / "release").touch()
            if name in ("hold-switch", "hold-edit"):
                request(root, run, 2, OTHER if name == "hold-switch" else PATH)
                respond(root, 2, result=[sym("current")])
                shown(run, "current")
            absent(run, "anchor", 0.32)


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/symbol-breadcrumbs/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
            start(run)
            shown(run, " canvas")
            for key, target in [
                ("7G", "stroke"),
                ("11G", "clear"),
                ("17G", "main"),
                ("gg", "canvas"),
            ]:
                send(run, key)
                s = wait(run, lambda s: s[0].endswith(" " + target))
                if target in ("stroke", "clear"):
                    require("Brush" in s[0], "missing parent")
            end(run)
        require((root / "src/scene.rs").read_text() == demo["SOURCE"], "example changed")


def scoped(exe, vm, name):
    if name == "preview":
        return preview(exe, vm)
    c = case(name, options={"disabled": "enabled=false", "off": "show_symbols=false"}.get(name, ""))
    if name == "scratch":
        c["files"] = {}

    def config(root, flags):
        if name == "no-server":
            del flags[-2:]
        if name == "file-only":
            del flags[6:8]
        if name == "provider-missing":
            (root / "unsupported").touch()
        if name == "outside":
            (root / "project").mkdir()
            flags += ["--root", "project"]
        if name == "unregistered":
            flags += ["--grant-symbols", "barbecue/Probe"]
        if name == "with-picker":
            picker = PLUGIN.parent / "lsp_symbols.lua"
            (root / picker.name).write_bytes(picker.read_bytes())
            flags[:0] = [
                "--plugin",
                picker.name,
                "--grant-symbols",
                "lsp_symbols/LspDocumentSymbols",
            ]
        if name == "coexist":
            (root / "inlay_hints.lua").write_bytes((PLUGIN.parent / "inlay_hints.lua").read_bytes())
            flags[:0] = ["--plugin", "inlay_hints.lua", "--grant-inlay-hints", "inlay_hints"]
            peer = root / "fixture"
            body = peer.read_text().replace(
                '"textDocumentSync": 1,', '"textDocumentSync": 1,"inlayHintProvider":True,'
            )
            body = body.replace(
                '    elif method == "textDocument/documentSymbol":',
                """    elif method=="textDocument/inlayHint":
        send(id=message["id"],result=[dict(position=dict(line=0,character=1),label="note",kind=1)])
    elif method == "textDocument/documentSymbol":""",
            )
            peer.write_text(body)

    if name in ("permissions", "bad-settings"):
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            root = Path(d)
            cfg, args = install(root, c, vm)
            bad = args[6:8]
            flags = [
                args[:4] + bad,
                args + bad,
                args[:6] + [bad[0], "other"],
                args[:6] + [bad[0], "barbecue/Invoke"],
                args[:2] + args[4:],
                args[2:],
                args[:6] + [bad[0]],
            ]
            if name == "bad-settings":
                (root / "red").mkdir()
                (root / "red/config.toml").write_text(
                    '[plugin_config.barbecue.icons.overrides]\nmethod="\\u001b"'
                )
                flags = [args + ["--check-config"]]
            for trial in flags:
                check = subprocess.run(
                    [exe, *trial],
                    cwd=d,
                    env=environment(root),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=7,
                )
                require(
                    check.returncode != 0 and b"Red K1:" in check.stderr + check.stdout,
                    "grant or setting accepted",
                )
        return
    with session(exe, vm, c, config) as (root, run):
        wait(run, lambda s: "Loaded barbecue" in s[-1])
        if name in ("coexist", "unregistered", "with-picker"):
            paint(root, run)
            if name == "coexist":
                wait(run, lambda s: "=> note" in s[1] and " paint" in s[0])
            elif name == "with-picker":
                command(run, "LspDocumentSymbols")
                request(root, run, 2)
                respond(root, 2, result=tree())
                wait(run, lambda s: "5 symbols" in str(s))
                send(run, "draw")
                wait(run, lambda s: "1/5" in str(s) and any("›" in r and "draw" in r for r in s))
                keys(run, ["Enter"])
                wait(run, lambda s: s[-2].endswith(" 3:9") and s[0].endswith(" draw"))
            else:
                command(run, "Probe")
                wait(run, lambda s: "unknown" in s[-1].lower())
                shown(run)
            return
        if name == "disabled":
            wait(run, lambda s: "mod paint" in s[0])
        elif name == "scratch":
            shown(run, "[No Name]")
        elif name == "outside":
            shown(run, "paint.rs")
            require("src" not in rows(run)[0], "outside parent")
        else:
            shown(run, "paint.rs")
        time.sleep(0.3)
        require(not (root / "request-0").exists(), "unexpected request")


def bad(exe, vm, name):
    with opened(exe, ONE, vm) as (root, run):
        initial(root, run)
        invalid = [sym("SECRET", (9, 4), (9, 6))]
        if name == "invalid-end":
            invalid = [sym("SECRET", (3, 0), (2, 0))]
        if name == "foreign-uri":
            invalid = [
                dict(
                    name="SECRET",
                    kind=6,
                    location=dict(uri="file:///not/authorized", range=region((0, 0), (1, 0))),
                )
            ]
        if name == "control-text":
            invalid = [sym("SECRET\x1b[2J")]
        if name == "wrong-shape":
            invalid = {"private": "SECRET"}
        if name == "bad-kind":
            invalid = [sym("SECRET", kind=64)]
        if name == "deep":
            for _ in range(70):
                invalid = [sym("SECRET", children=invalid)]
        if name == "oversize-name":
            invalid = [sym("SECRET" + "x" * 8192)]
        if name == "error":
            respond(root, 1, error=dict(code=-32801, message="SECRET"))
        elif name == "stray":
            respond(root, 1, result=tree(), stray=[sym("SECRET")])
            shown(run)
        else:
            respond(root, 1, result=invalid)
        wait(run, lambda s: (root / "sent-1").exists())
        time.sleep(0.2)
        screen = rows(run)
        require(
            "SECRET" not in str(screen) and "failed" not in screen[-1].lower(),
            "invalid reply surfaced",
        )
        if name != "stray":
            require(screen[0] == BASE, "wrong fallback")
        send(run, "iZ<Esc>")
        request(root, run, 2, PATH)
        respond(root, 2, result=[sym("recovered")])
        shown(run, "recovered")


def change(exe, vm, name):
    with opened(exe, TWO, vm) as (root, run):
        newest = initial(root, run, TWO)
        if name == "timeout":
            wait(run, lambda s: (root / f"cancel-{newest['id']}").exists(), seconds=7)
            respond(root, 1, result=[sym("old")])
            absent(run, "old")
            send(run, "iZ<Esc>")
            request(root, run, 2)
            respond(root, 2, result=tree())
            shown(run)
            return
        if name == "disconnect":
            respond(root, 1, exit=True)
            time.sleep(0.23)
            send(run, "j")
            wait(run, lambda s: s[-2].endswith(" 2:1") and s[0] == BASE)
            return
        if name == "unload":
            expect(run, "plugin-unload barbecue", "Unloaded barbecue")
            cancel(root, run, newest)
            respond(root, 1, result=tree())
            wait(run, lambda s: "mod paint" in s[0])
            expect(run, "plugin-load barbecue.lua", "Plugin load failed")
            return
        if name == "reload":
            expect(run, "plugin-reload barbecue", "Loaded barbecue")
            cancel(root, run, newest)
            request(root, run, 3, PATH)
            respond(root, 3, result=[sym("current")])
            shown(run, "current")
            respond(root, 1, result=[sym("previous")])
            absent(run, "previous")
            shown(run, "current")
            return
        if name == "replace-failure":
            (root / PLUGIN.name).write_text("bad =")
            expect(run, "plugin-reload barbecue", "Plugin load failed")
            respond(root, 1, result=tree())
            shown(run)
            return
        if name in ("cancel-switch", "cancel-edit"):
            switched = name == "cancel-switch"
            if switched:
                command(run, "bn")
                shown(run, "other.rs")
            else:
                send(run, "iZ<Esc>")
            cancel(root, run, newest)
            request(root, run, 2, OTHER if switched else PATH)
            respond(root, 2, result=[sym("current")])
            shown(run, "current")
            respond(root, 1, result=[sym("previous")])
            absent(run, "previous")
            return
        if name == "resize":
            run("resize-window", "-t", "pilot", "-x", "49", "-y", "16")
            wait(run, lambda s: len(s) == 16 and "paint.rs" in s[0])
            time.sleep(0.22)
            require(not (root / "request-2").exists(), "redundant request on resize")
        if name == "move-pending":
            send(run, "2j8l")
            wait(run, lambda s: s[-2].endswith(" 3:9"))
        if name == "empty":
            respond(root, 1, result=None)
            absent(run, "")
            return
        if name in ("many", "limit"):
            count = 1024 if name == "many" else 4097
            respond(root, 1, result=[sym(f"item{i}") for i in range(count)])
            shown(run, "item" + str(min(count, 4096) - 1))
            return
        respond(root, 1, result=tree())
        if name == "move-pending":
            shown(run, "draw")
            return
        shown(run)
        if name == "late":
            respond(root, 0, result=[sym("expired")])
            absent(run, "expired")
            shown(run)
        if name == "cached":
            command(run, "bn")
            request(root, run, 2, OTHER)
            respond(root, 2, result=[sym("Other")])
            shown(run, "Other")
            command(run, "bp")
            shown(run)
            absent(run, "Other")
            require(not (root / "request-3").exists(), "lost active outline cache")
        if name == "rapid":
            send(run, "2j8l3j3jgg2j")
            wait(run, lambda s: "draw" in s[0] and "3:9" in s[-2])
            require(not (root / "request-2").exists(), "motion resubmitted outline")
        if name == "same-position":
            send(run, "2j7l")
            wait(run, lambda s: s[0].endswith("Box") and s[-2].endswith(" 3:8"))
            send(run, "l")
            shown(run, "draw")
            send(run, "h")
            wait(run, lambda s: s[0].endswith("Box") and s[-2].endswith(" 3:8"))
        if name in ("refresh", "debounce"):
            send(run, "iAB")
            wait(run, lambda s: "ABmod" in s[1])
            when = time.monotonic_ns()
            send(run, "C<Esc>")
            msg = request(root, run, 2, PATH)
            require(msg["received_ns"] - when >= 90_000_000, "debounce skipped")
            require(" paint" in rows(run)[0], "lost pending trail")
            respond(root, 2, result=[sym("fresh")])
            shown(run, "fresh")
            if name == "refresh":
                send(run, "u")
                request(root, run, 3)
                respond(root, 3, result=tree())
                shown(run)
                require("[+]" not in rows(run)[-2], "outline entered history")
            else:
                time.sleep(0.2)
                require(not (root / "request-3").exists(), "timer not replaced")


def check(exe, vm, name):
    try:
        if name in RELAY:
            relay(exe, vm, name)
        elif name in SCOPED:
            scoped(exe, vm, name)
        elif name in BAD:
            bad(exe, vm, name)
        else:
            require(name in CHANGES, "unknown test")
            change(exe, vm, name)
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
        print(
            m, len(results[m]), "symbol grant, containment and lifecycle checks passed", flush=True
        )
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
