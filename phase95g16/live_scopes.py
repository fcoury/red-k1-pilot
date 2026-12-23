"""Adversarial per-file synchronization, callback routing and split scope checks."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_scopes import host, verify, fixed, require, environment
from reference_scopes import (
    ROOT,
    WORK,
    HERE,
    PLUGIN,
    red,
    opened,
    launch,
    start,
    end,
    install,
    requests,
    request,
    respond,
    document,
    activate,
    divide,
    serve,
    focus,
    wait,
    rows,
    resize,
    keys,
    send,
    command,
    perform,
)
from cases_scopes import case, FIRST, OTHER, DOC, SECOND, tree, sym, region

CORRUPT = [
    "swap",
    "window",
    "document",
    "action",
    "jump",
    "partial",
    "missing",
    "control",
    "inactive",
    "extra",
    "duplicate",
    "unlisted",
    "revision",
    "wrong-doc",
    "wrong-file",
    "negative",
    "repeat",
    "replay",
    "foreign",
    "extra-requests",
    "dead",
    "orphan",
]
HELD = [
    "hold-close",
    "hold-switch",
    "hold-edit",
    "hold-focus",
    "hold-unload",
    "hold-return",
    "hold-resize",
    "hold-reopen",
]
RELAY = [*CORRUPT, *HELD, "inject", "trace", "shared-trace"]
MALFORMED = [
    "surrogate",
    "invalid-end",
    "foreign-uri",
    "sibling-uri",
    "bad-name",
    "shape",
    "kind",
    "deep",
    "huge",
    "error",
    "stray",
    "null",
]
SCOPED = [
    "flags",
    "no-server",
    "prior",
    "disabled",
    "hidden",
    "unsupported",
    "outside",
    "both-outside",
    "unlisted-file",
    "new-file",
    "renamed",
    "renamed-shared",
    "scratch",
    "no-jump",
    "root",
    "demo",
]
CHANGES = [
    "move-pending",
    "focus-pending",
    "other-pending",
    "stale-edit",
    "shared-edit",
    "shared-undo",
    "shared-save",
    "shared-reload",
    "sibling-reload",
    "switch",
    "switch-back",
    "close",
    "close-other",
    "reload",
    "unload",
    "failed-reload",
    "unload-pending",
    "late",
    "timeout",
    "exit",
    "incremental",
    "full",
    "delayed-primary",
    "empty",
    "same-name",
    "large",
    "limit",
    "both-edited",
    "resize",
    "raced",
    "debounce",
    "diagnostics",
]
ALL = RELAY + MALFORMED + SCOPED + CHANGES
ONE = case("one")
BOTH = case("pair")
SAME = case("shared", same=True)


def wire(root):
    path = root / "wire"
    if not path.exists():
        return []
    lines = path.read_text().splitlines(keepends=True)
    return [json.loads(x) for x in lines if x.endswith("\n")]


def events(root, method):
    return [m["params"] for m in wire(root) if m.get("method") == "textDocument/" + method]


def assert_tracked(root, paths):
    live = set()
    names = {(root / p).as_uri() for p in paths}
    for message in wire(root):
        params = message.get("params") or {}
        method = message.get("method", "").split("/")[-1]
        if "textDocument" not in params:
            continue
        doc = params["textDocument"]
        uri = doc["uri"]
        require(uri in names, "non-authorized document sent")
        if method == "didOpen":
            require(uri not in live, "duplicate open")
            live.add(uri)
        else:
            require(uri in live, "use after close or missing open")
            if method == "didClose":
                live.remove(uri)
    return live


def shown(run, left="paint", right="scale"):
    def match(s):
        a, sep, b = s[0].partition("│")
        return sep and a.rstrip().endswith(" " + left) and b.rstrip().endswith(" " + right)

    return wait(run, match)


def single(run, label="paint"):
    wait(run, lambda s: "│" not in s[0] and s[0].endswith(" " + label))


def setup(root, run, c=BOTH):
    activate(root, run, c)
    single(run)
    divide(run, c)
    if not c["same"]:
        request(root, run, 2, OTHER)
        serve(root, run, c, 2)
    shown(run, right="paint" if c["same"] else "scale")


def latest(root, run, c, path, start_at):
    def find():
        ids = [
            i
            for i, m in enumerate(requests(root))
            if i >= start_at and document(root, c, m) == path
        ]
        return max(ids) if ids else None

    wait(run, lambda s: find() is not None)
    time.sleep(0.12)
    return find()


def clean(run):
    time.sleep(0.19)
    screen = rows(run)
    require(
        not any(word in str(screen) for word in ("OBSOLETE", "RETIRED", "FORGED", "SECRET")),
        "expired trail",
    )
    return screen


def action(run, cmd, label):
    command(run, cmd)
    wait(run, lambda s: label.lower() in s[-1].lower())


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        gate = Path(folder)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_scopes.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))

        def modify(root, flags):
            if name == "inject":
                (root / "extra.rs").write_text("fn forbidden() {}\n")

        c = SAME if name == "shared-trace" else BOTH
        with opened(exe, c, peer, modify=modify) as (root, run):
            activate(root, run, c)
            single(run)
            if name == "inject":
                command(run, "vsplit extra.rs")
                time.sleep(0.42)
                clean(run)
                assert_tracked(root, [FIRST])
                return
            divide(run, c)
            if name in CORRUPT:
                wait(run, lambda s: "mod paint" in s[0] and "mod scale" in s[0])
                time.sleep(0.14)
                s = rows(run)
                require("mod paint" in s[0] and "mod scale" in s[0], "invalid bar survived")
                require(len(requests(root)) == 2, "invalid request forwarded")
                return
            if not c["same"]:
                request(root, run, 2, OTHER)
                serve(root, run, c, 2)
            if name in HELD:
                wait(run, lambda s: (gate / "waiting").exists())
                if name == "hold-focus":
                    focus(run)
                if name == "hold-return":
                    focus(run)
                    wait(run, lambda s: "[1/2]" in s[-2])
                    focus(run)
                if name == "hold-close":
                    command(run, "close")
                if name == "hold-reopen":
                    command(run, "close")
                    command(run, "vsplit " + OTHER)
                if name == "hold-switch":
                    command(run, "bn")
                if name == "hold-edit":
                    send(run, "iZ<Esc>")
                if name == "hold-resize":
                    resize(run, 81, 24)
                if name == "hold-unload":
                    command(run, "plugin-unload barbecue")
                time.sleep(0.2)
                (gate / "release").touch()
                clean(run)
                (gate / "continue").touch()
                if name == "hold-close":
                    single(run)
                elif name == "hold-unload":
                    wait(run, lambda s: "mod scale" in s[0])
                elif name == "hold-switch":
                    shown(run, right="paint")
                elif name == "hold-edit":
                    index = latest(root, run, c, OTHER, 3)
                    respond(root, index, result=[sym("replacement")])
                    shown(run, right="replacement")
                else:
                    shown(run)
                clean(run)
                return
            shown(run, right="paint" if c["same"] else "scale")
            send(run, "2j9l")
            shown(run, right="draw" if c["same"] else "move")
            frames = list(map(json.loads, (gate / "trace").read_text().splitlines()))
            config = frames[0]["breadcrumbs"]
            require(
                config["split_symbols"]
                and config["symbols"]
                and config["split"]
                and "jumps" not in config,
                "initial grant",
            )
            for m in frames[1:]:
                if "breadcrumbs" not in m:
                    continue
                b = m["breadcrumbs"]
                require(
                    not (set(b) & {"split_symbols", "symbols", "jumps", "split", "options"}),
                    "grant replay",
                )
                windows = [b["window"]] + ([b["sibling"]] if "sibling" in b else [])
                require(
                    set(b["symbol_buffers"]) == {w["buffer_index"] for w in windows},
                    "wrong projected indexes",
                )
                require(
                    all("text" not in w and "uri" not in w for w in windows), "content disclosed"
                )
            require(
                not any(m.get("name") == "window_bar:action:barbecue" for m in frames),
                "action leaked",
            )


def malformed(exe, vm, name):
    with opened(exe, BOTH, vm) as (root, run):
        activate(root, run, BOTH)
        divide(run, BOTH)
        i = latest(root, run, BOTH, OTHER, 2)
        for n in range(2, i):
            respond(root, n, result=[])
        bad = [sym("SECRET", (9, 4), (9, 7))]
        if name == "invalid-end":
            bad = [sym("SECRET", (3, 2), (2, 0))]
        if name in ("sibling-uri", "foreign-uri"):
            uri = (root / FIRST).as_uri() if name == "sibling-uri" else "file:///forbidden"
            bad = [
                dict(name="SECRET", kind=6, location=dict(uri=uri, range=region((0, 0), (2, 2))))
            ]
        if name == "bad-name":
            bad = [sym("SECRET\x1b[2J")]
        if name == "shape":
            bad = dict(unexpected="SECRET")
        if name == "kind":
            bad = [sym("SECRET", kind=30)]
        if name == "deep":
            for _ in range(68):
                bad = [sym("SECRET", children=bad)]
        if name == "huge":
            bad = [sym("SECRET" + "a" * 8192)]
        if name == "null":
            bad = None
        if name == "error":
            respond(root, i, error=dict(code=-32801, message="SECRET"))
        elif name == "stray":
            respond(root, i, result=BOTH["symbols"][OTHER], stray=[sym("SECRET")])
        else:
            respond(root, i, result=bad)
        wait(run, lambda s: (root / f"sent-{i}").exists())
        clean(run)
        shown(run, right="scale" if name == "stray" else "scale.rs")
        send(run, "iZ<Esc>")
        index = latest(root, run, BOTH, OTHER, i + 1)
        respond(root, index, result=[sym("recovered")])
        shown(run, right="recovered")


def invalid_flags(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, BOTH, vm)
        grant = args[8:10]
        for flags in [
            grant,
            args + grant,
            args[:8] + grant[:1],
            args[:8] + grant[:1] + ["other"],
            args[:8] + grant[:1] + ["barbecue/Command"],
            args[:6] + grant,
            args[:4] + args[6:],
            args[:2] + args[4:],
            args[2:],
            args + ["--grant-breadcrumb-symbols", "barbecue"],
            args + ["--grant-breadcrumb-jumps", "barbecue"],
        ]:
            p = subprocess.run(
                [exe, *flags],
                cwd=root,
                env=environment(root),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(p.returncode and b"Red K1:" in p.stdout + p.stderr, "invalid grant accepted")


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/split-symbols/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
            start(run)
            single(run, "canvas")
            command(run, "vsplit src/palette.rs")
            shown(run, "canvas", "palette")
            send(run, "7G")
            shown(run, "canvas", "blend")
            focus(run)
            send(run, "11G")
            shown(run, "clear", "blend")
            command(run, "close")
            single(run, "blend")
            end(run)
        for name, text in demo["FILES"].items():
            require((root / name).read_text() == text, "demo changed")


def scoped(exe, vm, name):
    if name == "flags":
        return invalid_flags(exe, vm)
    if name == "demo":
        return preview(exe, vm)
    c = case(
        name, options={"disabled": "enabled=false", "hidden": "show_symbols=false"}.get(name, "")
    )
    if name == "scratch":
        c["files"] = {}

    def modify(root, flags):
        if name == "no-server":
            del flags[-2:]
        if name == "prior":
            del flags[8:10]
        if name == "unsupported":
            (root / "unsupported").touch()
        if name in ("root", "outside", "both-outside"):
            (root / "empty").mkdir()
            flags += ["--root", dict(root="lib", outside="src", **{"both-outside": "empty"})[name]]
        if name == "unlisted-file":
            (root / "extra.rs").write_text("fn secret() {}\n")

    with opened(exe, c, vm, modify=modify) as (root, run):
        if name == "scratch":
            command(run, "vsplit")
            wait(run, lambda s: s[0].count("[No Name]") == 2)
            require(not events(root, "didOpen"), "sent scratch")
            return
        if name in ("disabled", "hidden", "unsupported", "no-server", "prior"):
            divide(run, c)
            if name == "disabled":
                wait(run, lambda s: "mod scale" in s[0])
            else:
                shown(run, "paint.rs", "scale.rs")
            time.sleep(0.23)
            require(not requests(root), "unauthorized request")
            return
        if name in ("outside", "root", "both-outside"):
            if name == "outside":
                activate(root, run, c)
            divide(run, c)
            if name == "root":
                request(root, run, 0, OTHER)
                serve(root, run, c)
            shown(
                run,
                "paint" if name == "outside" else "paint.rs",
                "scale" if name == "root" else "scale.rs",
            )
            permitted = {"outside": [FIRST], "root": [OTHER], "both-outside": []}[name]
            assert_tracked(root, permitted)
            require(
                all(document(root, c, m) in permitted for m in requests(root)), "outside symbols"
            )
            return
        if name in ("unlisted-file", "new-file"):
            activate(root, run, c)
            command(run, "vsplit extra.rs")
            shown(run, "paint", "extra.rs")
            send(run, "iPRIVATE<Esc>")
            time.sleep(0.4)
            require("PRIVATE" not in str(wire(root)), "leaked edit")
            assert_tracked(root, [FIRST])
            return
        if name == "no-jump":
            setup(root, run)
            send(run, "2j9l")
            s = shown(run, right="move")
            x = s[0].index("Pen") + 1
            run("send-keys", "-t", "pilot", "-H", *[f"{b:02x}" for b in f"\x1b[<0;{x};1M".encode()])
            time.sleep(0.22)
            require(rows(run)[-2].endswith(" 3:10 [2/2]"), "unauthorized jump")
            return
        c["same"] = name == "renamed-shared"
        setup(root, run, c)
        command(run, "w new.rs")
        if c["same"]:
            wait(run, lambda s: s[0].count("new.rs") == 2)
        else:
            shown(run, "paint", "new.rs")
        time.sleep(0.24)
        require((root / "new.rs").exists(), "missing explicit save")
        assert_tracked(root, [FIRST, OTHER])
        require("new.rs" not in str(wire(root)), "renamed path leaked")


def changed(exe, vm, name):
    same = name.startswith("shared-")
    c = case(name, same=same)

    def modify(root, flags):
        if name == "incremental":
            (root / "incremental").touch()
        if name == "diagnostics":
            server = root / "fixture"
            ask = '        uri = message["params"]["textDocument"]["uri"]'
            server.write_text(
                server.read_text().replace(
                    ask,
                    ask
                    + """
        send(method="textDocument/publishDiagnostics", params=dict(uri=uri,diagnostics=[dict(message=Path(uri).name)]))""",
                )
            )

    with opened(exe, c, vm, modify=modify) as (root, run):
        if name in ("delayed-primary", "other-pending", "raced"):
            request(root, run, 1, FIRST)
            divide(run, c)
            second = latest(root, run, c, OTHER, 2)
            first = latest(root, run, c, FIRST, 0)
            if name == "other-pending":
                focus(run)
                wait(run, lambda s: "[1/2]" in s[-2])
                send(run, "8j")
                time.sleep(0.24)
                first = latest(root, run, c, FIRST, 0)
                second = latest(root, run, c, OTHER, 2)
            respond(root, second, result=c["symbols"][OTHER])
            shown(run, "paint.rs", "scale")
            if name == "raced":
                focus(run)
                send(run, "iZ<Esc>")
                index = latest(root, run, c, FIRST, first + 1)
                respond(root, first, result=[sym("OBSOLETE")])
                respond(root, index, result=[sym("updated")])
                shown(run, "updated", "scale")
            else:
                respond(root, first, result=c["symbols"][FIRST])
                shown(run, "free" if name == "other-pending" else "paint", "scale")
            clean(run)
            assert_tracked(root, [FIRST, OTHER])
            return

        activate(root, run, c)
        single(run)
        divide(run, c)
        if same:
            shown(run, right="paint")
            require(
                len(requests(root)) == 2 and len(events(root, "didOpen")) == 1,
                "shared outline duplicated",
            )
            i = 1
        else:
            i = latest(root, run, c, OTHER, 2)
            if name in ("close", "switch", "switch-back", "unload-pending", "stale-edit"):
                if name == "close":
                    command(run, "close")
                if name in ("switch", "switch-back"):
                    command(run, "bn")
                if name == "unload-pending":
                    command(run, "plugin-unload barbecue")
                if name == "stale-edit":
                    send(run, "iZ<Esc>")
                rid = requests(root)[i]["id"]
                wait(run, lambda s: (root / f"cancel-{rid}").exists())
                if name == "switch-back":
                    command(run, "bp")
                respond(root, i, result=[sym("OBSOLETE")])
                if name == "close":
                    single(run)
                elif name == "unload-pending":
                    wait(run, lambda s: "mod scale" in s[0])
                elif name == "switch":
                    shown(run, right="paint")
                else:
                    n = latest(root, run, c, OTHER, i + 1)
                    respond(root, n, result=[sym("current")])
                    shown(run, right="current")
                clean(run)
                return
            if name == "timeout":
                rid = requests(root)[i]["id"]
                wait(run, lambda s: (root / f"cancel-{rid}").exists(), seconds=7)
                respond(root, i, result=[sym("OBSOLETE")])
                clean(run)
                shown(run, right="scale.rs")
                send(run, "iZ<Esc>")
                n = latest(root, run, c, OTHER, i + 1)
                respond(root, n, result=[sym("after")])
                shown(run, right="after")
                return
            if name == "exit":
                respond(root, i, exit=True)
                time.sleep(0.22)
                send(run, "j")
                wait(run, lambda s: s[-2].endswith(" 2:1 [2/2]"))
                return
            if name == "move-pending":
                send(run, "2j9l")
            if name == "focus-pending":
                focus(run)
                wait(run, lambda s: "[1/2]" in s[-2])
                time.sleep(0.18)
                i = latest(root, run, c, OTHER, 2)
            if name in ("large", "limit"):
                count = 4097 if name == "limit" else 1024
                respond(root, i, result=[sym(f"N{k}") for k in range(count)])
                shown(run, right=f"N{min(count,4096)-1}")
                return
            if name == "same-name":
                respond(root, i, result=[sym("paint")])
                shown(run, right="paint")
                send(run, "2j9l")
                time.sleep(0.25)
                shown(run, right="paint")
                return
            respond(root, i, result=c["symbols"][OTHER])
            shown(run, right="move" if name == "move-pending" else "scale")
            if name in ("move-pending", "focus-pending"):
                return
        if name == "late":
            respond(root, 0, result=[sym("OBSOLETE")])
            clean(run)
            return
        if name == "resize":
            resize(run, 55, 20)
            shown(run)
            resize(run, 80, 24)
            shown(run)
            require(len(requests(root)) == i + 1, "unnecessary refresh")
            return
        if name == "close-other":
            focus(run)
            wait(run, lambda s: "[1/2]" in s[-2])
            command(run, "close")
            single(run, "scale")
            wait(run, lambda s: len(events(root, "didClose")) == 1)
            require(
                assert_tracked(root, [FIRST, OTHER]) == {(root / OTHER).as_uri()},
                "wrong document retained",
            )
            return
        if name == "unload":
            action(run, "plugin-unload barbecue", "Unloaded")
            wait(run, lambda s: "mod paint" in s[0] and "mod scale" in s[0])
            return
        if name == "failed-reload":
            (root / "barbecue.lua").write_text("bad =")
            action(run, "plugin-reload barbecue", "failed")
            send(run, "2j9l")
            shown(run, right="move")
            return
        if name == "reload":
            action(run, "plugin-reload barbecue", "Loaded")
            latest(root, run, c, FIRST, i + 1)
            latest(root, run, c, OTHER, i + 1)
            serve(root, run, c, i + 1)
            shown(run)
            return
        if name == "diagnostics":
            action(run, "diagnostics", "scale.rs")
            require("paint.rs" not in rows(run)[-1], "inactive diagnostics")
            return
        if name in ("full", "incremental"):
            for k in range(4):
                focus(run)
                wait(run, lambda s: ("[1/2]" if k % 2 == 0 else "[2/2]") in s[-2])
            require(
                len(events(root, "didOpen")) == 2 and not events(root, "didClose"),
                "focus reopened documents",
            )
            require(len(requests(root)) == i + 1, "focus refreshed valid outlines")
            send(run, "iZ<Esc>")
            n = latest(root, run, c, OTHER, i + 1)
            logs = wire(root)
            edits = events(root, "didChange")
            require(
                len(edits) == 1 and edits[0]["textDocument"]["uri"] == (root / OTHER).as_uri(),
                "wrong changed file",
            )
            update = edits[0]["contentChanges"][0]
            if name == "full":
                require(update == dict(text="Z" + SECOND), "wrong full update")
            else:
                require(
                    update["text"] == "Z" and update["range"] == region((0, 0), (0, 0)),
                    "wrong incremental update",
                )
            require(
                max(k for k, m in enumerate(logs) if m.get("method") == "textDocument/didChange")
                < next(k for k, m in enumerate(logs) if m.get("id") == requests(root)[n]["id"]),
                "outline before edit",
            )
            respond(root, n, result=[sym("edited")])
            shown(run, right="edited")
            require(len(assert_tracked(root, [FIRST, OTHER])) == 2, "lost tracked file")
            return
        if name == "both-edited":
            send(run, "iX<Esc>")
            second = latest(root, run, c, OTHER, i + 1)
            focus(run)
            send(run, "iY<Esc>")
            first = latest(root, run, c, FIRST, second + 1)
            respond(root, first, result=[sym("first")])
            respond(root, second, result=[sym("second")])
            shown(run, "first", "second")
            require(len(assert_tracked(root, [FIRST, OTHER])) == 2, "wrong streams")
            return
        if name == "empty":
            send(run, "iZ<Esc>")
            n = latest(root, run, c, OTHER, i + 1)
            respond(root, n, result=[])
            wait(run, lambda s: (root / f"sent-{n}").exists())
            time.sleep(0.2)
            send(run, "2j9l")
            shown(run, right="move")
            return
        if name == "debounce":
            send(run, "iAB")
            wait(run, lambda s: "ABmod scale" in s[1])
            start_time = time.monotonic_ns()
            send(run, "C<Esc>")
            n = latest(root, run, c, OTHER, i + 1)
            require(requests(root)[n]["received_ns"] - start_time >= 90_000_000, "missing debounce")
            respond(root, n, result=[sym("new")])
            shown(run, right="new")
            return
        require(
            name
            in ("shared-save", "shared-reload", "shared-edit", "shared-undo", "sibling-reload"),
            "unhandled change",
        )
        path = FIRST if same else OTHER
        if name == "shared-save":
            command(run, "w")
        elif name in ("shared-reload", "sibling-reload"):
            command(run, "e!")
        else:
            send(run, "iZ<Esc>")
        n = latest(root, run, c, path, i + 1)
        respond(root, n, result=[sym("refreshed")])
        shown(run, "refreshed" if same else "paint", "refreshed")
        if name == "shared-undo":
            send(run, "u")
            n = latest(root, run, c, FIRST, n + 1)
            respond(root, n, result=tree())
            shown(run, right="paint")
            require("[+]" not in rows(run)[-2], "outline altered history")
        if name == "shared-save":
            require(len(events(root, "didSave")) == 1, "duplicate save")


def check(exe, vm, name):
    fn = (
        relay
        if name in RELAY
        else malformed if name in MALFORMED else scoped if name in SCOPED else changed
    )
    try:
        fn(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(name) from exc
    return name


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    result = {}
    require(len(ALL) == len(set(ALL)), "duplicate case")
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            result[mode] = list(
                pool.map(lambda name: check(host.program(mode), host.worker(mode), name), ALL)
            )
        print(mode, len(ALL), "isolation, delivery and lifecycle probes passed", flush=True)
    verify(receipt)
    (WORK / "live.json").write_text(json.dumps(result, indent=2) + "\n")
