"""Exercise edits, invalidation, grants and malformed worker replies in real terminals."""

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
from reference_hints import (
    ROOT,
    HERE,
    WORK,
    PLUGIN,
    PROFILES,
    red,
    request,
    respond,
    opened,
    command,
    keys,
    send,
    rows,
    launch,
    ready,
    start,
    end,
    wait,
    install,
    details,
)
from cases_hints import case, hint, sample, DOC, PARAMETERS
from revision import malformed
from verify_hints import verify, host, fixed, require
from terminal import environment
from verify_g import expect

BASIC = case("probe", sample())
REQUEST = ["range", "column", "first-id", "duplicate", "extra-request", "forged-uri"]
MARK = [
    "missing",
    "stale",
    "wrong-id",
    "extra",
    "empty-forged",
    "buffer",
    "line",
    "priority",
    "color",
    "bold",
    "italic",
    "anchor",
    "control",
    "newline",
    "oversize",
    "unicode-break",
    "repeated",
    "too-many",
    "die",
]
RELAY = [*REQUEST, *MARK, "hold-ready", "hold-load", "hold", "visibility"]
SCOPED = [
    "no-server",
    "unsupported",
    "denied",
    "permissions",
    "bad-setting",
    "guides",
    "progress",
    "preview",
]
BAD = [
    "surrogate",
    "control-label",
    "bad-kind",
    "oversize-label",
    "bad-part",
    "negative",
    "bad-result",
    "past-end",
    "off-screen",
    "too-many-parts",
    "error",
    "timeout",
]
ORDINARY = [
    "retry-limit",
    "reordered",
    "debounce",
    "cursor",
    "unload",
    "reload",
    "unload-pending",
    "failed-reload",
    "edit",
    "undo",
    "scroll",
    "switch",
    "resize",
    "clear",
    "labels-limit",
    "line-limit",
    "record-limit",
    "dirty",
    "disconnect",
    "emoji-clip",
    "stray",
]
ALL = [*RELAY, *SCOPED, *BAD, *ORDINARY]


def shown(run, text="visible", line=1):
    return wait(run, lambda s: ("=> " + text) in s[line])


def absent(run, forbidden="=>", delay=0.2):
    time.sleep(delay)
    s = rows(run)
    require(forbidden not in str(s), f"unexpected text {s[:3]}")


def wait_cancel(root, run, req):
    wait(run, lambda s: (root / f"cancel-{req['id']}").is_file())


def paint(root, run, index=0):
    request(root, run, index)
    respond(root, index, result=[hint("visible")])
    shown(run)


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        folder = Path(d)
        relay = folder / "relay"
        relay.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_hints.py").read_text())
        relay.chmod(0o700)
        (folder / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))
        # A rejected ready frame may replace the load notice immediately.
        session = (
            loading(exe, relay)
            if name in REQUEST or name == "hold-load"
            else opened(exe, BASIC, relay)
        )
        with session as (root, run):
            if name not in REQUEST + ["hold-load", "hold-ready"]:
                request(root, run)
                if name == "visibility":
                    value = hint(
                        [
                            dict(
                                value="visible",
                                tooltip="SECRET",
                                location=dict(uri="file:///hidden", range={}),
                                command=dict(command="save", title="SECRET"),
                            )
                        ],
                        tooltip="SECRET",
                        data={"text": "PRIVATE"},
                        textEdits=[],
                    )
                    respond(root, result=[value])
                    shown(run)
                    trace = (folder / "trace").read_text()
                    require(
                        all(k not in trace for k in ["SECRET", "/hidden", "PRIVATE", "textEdits"]),
                        "metadata leak",
                    )
                    for line in trace.splitlines():
                        m = json.loads(line)
                        if "view" in m:
                            view = m["view"]["viewport"]
                            require(
                                set(view) == {"buffer_index", "rows"}
                                and all(set(r) == {"line"} for r in view["rows"]),
                                "expanded grant",
                            )
                    return
                respond(root, result=[] if name == "empty-forged" else [hint("FORGED")])
            if name.startswith("hold"):
                wait(run, lambda s: (folder / "waiting").exists())
                send(run, "iZ<Esc>")
                wait(run, lambda s: "Zfn" in s[0])
                (folder / "release").touch()
                paint(root, run, 1 if name == "hold" else 0)
                absent(run, "FORGED")
            else:
                wait(run, lambda s: "Failed:" in s[-1] or "failed" in s[-1].lower())
                absent(run, "FORGED")
                if name in REQUEST:
                    require(not (root / "request-0").exists(), "forged request escaped")
                if name in MARK:
                    absent(run, "=>", 0)


@contextmanager
def loading(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, server, args = install(root, BASIC, vm)
        with launch(exe, root, args + ["sample.rs"], settings=cfg) as run:
            start(run)
            yield root, run
            end(run)


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/inlay-hints/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:], settings=PARAMETERS) as run:
            start(run)
            wait(
                run,
                lambda s: "let width = 12; => i32" in s[10] and "<- (width,height) => i32" in s[13],
            )
            send(run, "10j$i.5<Esc>")
            wait(run, lambda s: "let width = 12.5; => f64" in s[10] and "[+]" in s[-2])
            expect(run, "plugin-unload inlay_hints", "Unloaded inlay_hints")
            absent(run)
            end(run)


def scoped(exe, vm, name):
    if name == "preview":
        return preview(exe, vm)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, server, args = install(root, BASIC, vm)
        if name in ("permissions", "bad-setting"):
            flags = [
                args[:2] + args[4:],
                args + args[2:4],
                args + args[4:6],
                args[2:],
                args[:4] + ["--grant-inlay-hints", "../bad"],
                args + ["--grant-viewport", "inlay_hints"],
                args + ["--grant-progress", "inlay_hints"],
            ]
            if name == "bad-setting":
                (root / "red").mkdir()
                (root / "red/config.toml").write_text(PARAMETERS.replace("true", "42"))
                flags = [args + ["--check-config"]]
            for f in flags:
                trial = subprocess.run(
                    [exe, *f],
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
        if name == "no-server":
            args = args[:-2]
        if name == "unsupported":
            (root / "unsupported").touch()
        if name == "denied":
            del args[4:6]
        if name in ("guides", "progress"):
            grant, owner = (
                ("viewport", "indent_guides") if name == "guides" else ("progress", "fidget")
            )
            src = PLUGIN.parent / (owner + ".lua")
            (root / src.name).write_bytes(src.read_bytes())
            args = ["--plugin", src.name, "--grant-" + grant, owner, *args]
            if name == "progress":
                server.write_text(
                    server.read_text().replace(
                        "send(id=key, **value)",
                        """send(id=key, **value)
            send(method="$/progress",params=dict(token="index",value=dict(kind="begin",title="Indexing")))""",
                    )
                )
        with launch(exe, root, args + ["sample.rs"], settings=cfg) as run:
            start(run)
            if name == "denied":
                wait(run, lambda s: "Plugin load failed" in s[-1])
            else:
                wait(run, lambda s: "Loaded inlay_hints" in s[-1])
            if name in ("guides", "progress"):
                paint(root, run)
                if name == "guides":
                    wait(run, lambda s: "│" in s[1] and "=> visible" in s[1])
                else:
                    wait(run, lambda s: "Indexing" in str(s) and "=> visible" in s[1])
                expect(run, "plugin-unload " + owner, "Unloaded " + owner)
                shown(run)
            else:
                absent(run, delay=0.7)
                require(not (root / "request-0").exists(), "ungranted operation")
            end(run)


def invalid(exe, vm, name):
    c = malformed() if name == "surrogate" else BASIC
    if name == "off-screen":
        c = case(name, [], doc="let item = 1;\n" * 40)
    with opened(exe, c, vm) as (root, run):
        first = request(root, run)
        data = {
            "surrogate": c["result"],
            "control-label": [hint("SECRET\x1b[2J")],
            "bad-kind": [hint("SECRET", kind="1")],
            "oversize-label": [hint("x" * 65537)],
            "bad-part": [hint([dict(value=False)])],
            "negative": [hint(line=-1)],
            "bad-result": {},
            "past-end": [hint(col=12345)],
            "off-screen": [hint(line=30)],
            "too-many-parts": [hint([dict(value="x")] * 4097)],
        }
        if name == "error":
            respond(root, error=dict(code=-32801, message="SECRET"))
        elif name != "timeout":
            respond(root, result=data[name])
        second = request(root, run, 1, seconds=8)
        require(second["id"] != first["id"] and second["params"] == first["params"], "wrong retry")
        require(second["received_ns"] - first["received_ns"] >= 450_000_000, "early retry")
        absent(run, "=>", 0)
        absent(run, "SECRET", 0)
        if name == "timeout":
            wait_cancel(root, run, first)
            respond(root, result=[hint("stale")])
        row = 0 if name == "surrogate" else 1
        respond(root, 1, result=[hint("restored", row, 1)])
        shown(run, "restored", row)
        absent(run, "stale")


def ordinary(exe, vm, name):
    c = BASIC
    if name == "reordered":
        c = case(name, sample(), PARAMETERS)
    if name == "switch":
        c = dict(BASIC, files={"sample.rs": DOC, "other.rs": "fn other() {}\n"})
    if name in ("scroll", "resize"):
        c = case(name, [], doc="let a = 2;\n" * 65)
    if name == "emoji-clip":
        c = case(name, [], doc="a" * 71 + "\n")
    with opened(exe, c, vm) as (root, run):
        req = request(root, run)
        if name == "retry-limit":
            for i in range(9):
                req = request(root, run, i)
                respond(root, i, error=dict(code=-32801, message="SECRET"))
            time.sleep(0.7)
            require(not (root / "request-9").exists(), "retry limit")
            absent(run, "SECRET", 0)
            send(run, "iZ<Esc>")
            paint(root, run, 9)
            return
        if name == "reordered":
            wait_cancel(root, run, req)
            paint(root, run, 1)
            respond(root, result=[hint("earlier")])
            absent(run, "earlier")
            shown(run)
            return
        if name in ("scroll", "switch", "resize", "edit", "debounce"):
            file = "sample.rs"
            if name == "scroll":
                send(run, "31j")
            if name == "switch":
                file = "other.rs"
                command(run, "bn")
            if name == "resize":
                run("resize-window", "-t", "pilot", "-x", "64", "-y", "18")
            if name == "edit":
                send(run, "iZ<Esc>")
            if name == "debounce":
                send(run, "iABC")
                wait(run, lambda s: "ABCfn" in s[0])
                when = time.monotonic_ns()
                send(run, "Z<Esc>")
            wait_cancel(root, run, req)
            again = request(root, run, 1, file)
            if name == "debounce":
                require(again["received_ns"] - when >= 95_000_000, "debounce skipped")
            region = again["params"]["range"]
            start_line = region["start"]["line"]
            if name == "scroll":
                require(start_line == 13, "wrong scroll")
            if name == "resize":
                require(region["end"]["line"] == 16, "wrong height")
            respond(root, 1, result=[hint("new", start_line, 1)])
            shown(run, "new", 0)
            respond(root, result=[hint("old", 0, 1)])
            absent(run, "old")
            shown(run, "new", 0)
            require(not (root / "request-2").exists(), "redundant request")
            return
        if name == "unload-pending":
            expect(run, "plugin-unload inlay_hints", "Unloaded inlay_hints")
            wait_cancel(root, run, req)
            respond(root, result=sample())
            absent(run)
            expect(run, "plugin-load inlay_hints.lua", "Plugin load failed")
            return
        if name == "disconnect":
            respond(root, exit=True)
            time.sleep(0.3)
            send(run, "j")
            wait(run, lambda s: s[-2].endswith(" 2:1"))
            absent(run)
            return
        if name == "record-limit":
            respond(root, result=[hint("HIDDEN", kind=3)] * 256 + [hint("OVER")])
            absent(run)
            require(not (root / "request-1").exists(), "unexpected retry")
            return
        if name == "line-limit":
            respond(root, result=[hint("x")] * 24 + [hint("OVER", col=0)])
            shown(run, ",".join(["x"] * 24))
            absent(run, "OVER")
            return
        if name == "labels-limit":
            respond(root, result=[hint("x" * 65520)])
            shown(run, "xxxxx")
            return
        if name == "emoji-clip":
            respond(root, result=[hint("🌐", 0, 1)])
            wait(run, lambda s: " =>" in s[0])
            absent(run, "🌐")
            return
        if name == "stray":
            respond(root, result=[hint("visible")], stray=[hint("OVER")])
            shown(run)
            absent(run, "OVER")
            return
        paint(root, run)
        if name == "cursor":
            send(run, "2j3l")
            wait(run, lambda s: s[-2].endswith(" 3:4"))
            shown(run)
            time.sleep(0.2)
            require(not (root / "request-1").exists(), "cursor invalidated the visible range")
        if name in ("dirty", "undo", "clear"):
            send(run, "iZ<Esc>")
            request(root, run, 1)
            absent(run, delay=0)
            respond(root, 1, result=[] if name == "clear" else [hint("edited")])
            if name == "clear":
                absent(run)
            else:
                shown(run, "edited")
            if name == "undo":
                send(run, "u")
                paint(root, run, 2)
                require(
                    "[+]" not in rows(run)[-2] and "Zfn" not in rows(run)[0], "hint entered history"
                )
            if name == "dirty":
                require("[+]" in rows(run)[-2] and "Zfn" in rows(run)[0], "unsaved edit lost")
        if name == "unload":
            expect(run, "plugin-unload inlay_hints", "Unloaded inlay_hints")
            absent(run)
            send(run, "iZ<Esc>")
            time.sleep(0.23)
            require(not (root / "request-1").exists(), "timer after retirement")
        if name == "failed-reload":
            (root / PLUGIN.name).write_text("oops =")
            expect(run, "plugin-reload inlay_hints", "Plugin load failed")
            shown(run)
            send(run, "iZ<Esc>")
            paint(root, run, 1)
        if name == "reload":
            expect(run, "plugin-reload inlay_hints", "Loaded inlay_hints")
            request(root, run, 1)
            absent(run, delay=0)
            respond(root, 1, result=[hint("restored")])
            shown(run, "restored")


def check(exe, vm, name):
    try:
        if name in RELAY:
            relay(exe, vm, name)
        elif name in SCOPED:
            scoped(exe, vm, name)
        elif name in BAD:
            invalid(exe, vm, name)
        else:
            require(name in ORDINARY, "unknown test")
            ordinary(exe, vm, name)
    except Exception as error:
        raise RuntimeError(name) from error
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
        print(
            m, len(results[m]), "hint permission, delivery and lifecycle checks passed", flush=True
        )
    verify(receipt)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
