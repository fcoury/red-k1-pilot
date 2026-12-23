"""Verify independent edits, save text, initialization order and complete LSP lifetimes."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_scopes import WORK, host, verify, require, fixed
from live_scopes import (
    BOTH,
    SAME,
    assert_tracked,
    wire,
    events,
    setup,
    install,
    launch,
    start,
    end,
    wait,
    command,
    divide,
    send,
    focus,
    rows,
    serve,
    shown,
    action,
    requests,
    request,
    opened,
    latest,
    respond,
    single,
)
from reference_scopes import PROFILES, red, activate, frame, compare
from cases_scopes import FIRST, OTHER, case, sym, DOC, SECOND

TRANSPORT = [
    "delayed",
    "delayed-close",
    "delayed-edit",
    "delayed-swap",
    "delayed-save",
    "delayed-rename",
    "delayed-shared",
    "save-both",
    "incremental-save",
    "switch-shared",
    "immediate-quit",
    "unlisted-quit",
]
RENDER = [
    "save-left",
    "save-right",
    "save-shared",
    "edit-active",
    "edit-shared",
    "empty-active",
    "empty-shared",
    "sibling-error",
    "sibling-empty",
    "close-active",
    "close-sibling",
    "cached-return",
]


def transport(exe, vm, name):
    shared = name in ("delayed-shared", "switch-shared")
    c = SAME if shared else BOTH
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        root = Path(directory)
        cfg, args = install(root, c, vm)
        peer = root / "fixture"
        script = peer.read_text().replace(
            '2 if (root / "incremental").exists() else 1',
            '{"openClose":True,"change":2,"save":{"includeText":True}}',
        )
        require("includeText" in script, "server fixture drift")
        if name.startswith("delayed"):
            script = script.replace(
                '    if method == "initialize":',
                """    if method == "initialize":
        until=time.monotonic()+5
        while not (root/"allow").exists() and time.monotonic()<until:time.sleep(.01)""",
            )
        peer.write_text(script)
        with launch(exe, root, args + list(c["files"]), settings=cfg) as run:
            start(run)
            wait(run, lambda s: "Loaded barbecue" in s[-1])
            divide(run, c)
            edits = {}
            if name in ("delayed-edit", "delayed-save", "save-both", "incremental-save"):
                for path, key in [(OTHER, "X"), (FIRST, "Y")]:
                    if name != "save-both":
                        send(run, "i" + key + "<Esc>")
                        edits[path] = key + c["files"][path]
                        wait(run, lambda s: key + "mod" in s[1])
                    if name != "delayed-edit":
                        action(run, "w", "Written")
                    focus(run)
                    wait(run, lambda s: ("[1/2]" if path == OTHER else "[2/2]") in s[-2])
            if name == "delayed-swap":
                for n in range(3):
                    focus(run)
                    wait(run, lambda s: ("[1/2]" if n % 2 == 0 else "[2/2]") in s[-2])
            if name == "delayed-rename":
                action(run, "w private.rs", "Written")
            if name == "unlisted-quit":
                (root / "private.rs").write_text("SECRET\n")
                command(run, "e private.rs")
                wait(run, lambda s: "private.rs" in s[-2])
            if name in ("delayed-close", "switch-shared"):
                command(run, "close")
                wait(run, lambda s: "[2/2]" not in s[-2])
            (root / "allow").touch()
            if name != "immediate-quit":
                wait(run, lambda s: bool(events(root, "didOpen")))
                time.sleep(0.26)
                serve(root, run, c)
                if name in ("delayed-swap", "delayed"):
                    shown(run)
            end(run)
        messages = wire(root)
        require(any(row.get("method") == "shutdown" for row in messages), "missing shutdown")
        require(not assert_tracked(root, [FIRST, OTHER]), "unclosed document")
        require(
            "private.rs" not in str(messages) and "SECRET" not in str(messages),
            "document escaped grant",
        )
        texts = {}
        saved = {}
        versions = {}
        for m in messages:
            method = m.get("method", "").split("/")[-1]
            if method not in ("didOpen", "didChange", "didSave"):
                continue
            params = m["params"]
            doc = params["textDocument"]
            path = next(p for p in c["files"] if doc["uri"] == (root / p).as_uri())
            if method == "didSave":
                require(params["text"] == texts[path], "wrong saved bytes")
                saved[path] = params["text"]
                continue
            require(doc["version"] > versions.get(path, 0), "repeated document version")
            versions[path] = doc["version"]
            if method == "didOpen":
                texts[path] = doc["text"]
            else:
                for edit in params["contentChanges"]:
                    r = edit["range"]
                    require(
                        r["start"] == r["end"] == dict(line=0, character=0),
                        "invalid incremental range",
                    )
                    texts[path] = edit["text"] + texts[path]
        expected = dict(c["files"])
        expected.update(edits)
        require(all(expected[p] == v for p, v in texts.items()), "mixed document content")
        if shared:
            require(len(events(root, "didOpen")) == 1, "duplicate shared open")
        if name in ("delayed-save", "save-both", "incremental-save"):
            require(
                saved == expected and len(events(root, "didSave")) == 2,
                "incorrect includeText save",
            )
            for p, v in saved.items():
                require((root / p).read_text() == v, "saved file mismatch")
    return name


CHECKS = ["burst-close", "burst-switch", "reload-shared", "reload-distinct", "error-after-delete"]
PRIVATE = ["redirect-active", "redirect-shared", "redirect-leaf", "alias", "burst-rename"]


def protected_read(exe, vm, name):
    if name == "burst-rename":
        with opened(exe, BOTH, vm) as (root, run):
            setup(root, run)
            send(run, "2j9l" + "jjjkkk" * 5 + ":w new.rs\r")
            shown(run, "paint", "new.rs")
            focus(run)
            send(run, "2j9l")
            shown(run, "draw", "new.rs")
            assert_tracked(root, [FIRST, OTHER])
        return name
    if name == "alias":
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            root = Path(d)
            cfg, args = install(root, BOTH, vm)
            (root / "alias").symlink_to(root / "lib", target_is_directory=True)
            with launch(exe, root, args + [FIRST, "alias/scale.rs"], settings=cfg) as run:
                start(run)
                setup(root, run)
                require(
                    len(assert_tracked(root, [FIRST, OTHER])) == 2, "resolved startup alias lost"
                )
                end(run)
        return name
    shared = name == "redirect-shared"
    c = SAME if shared else BOTH
    path = FIRST if shared else OTHER
    # Both paths are disposable, including the symlink target outside the root.
    with tempfile.TemporaryDirectory(dir=WORK) as outside, opened(exe, c, vm) as (root, run):
        setup(root, run, c)
        source = root / path
        target = Path(outside) / source.name
        target.write_text("OUTSIDE-RELOAD\n")
        leaf = name == "redirect-leaf"
        original = source if leaf else source.parent
        backup = root / "old"
        original.rename(backup)
        original.symlink_to(target if leaf else target.parent, target_is_directory=not leaf)
        try:
            prior = len(requests(root))
            command(run, "e!")
            time.sleep(0.28)
            require(
                "OUTSIDE-RELOAD" not in str(rows(run)) + str(wire(root)), "redirected file loaded"
            )
            require(len(requests(root)) == prior, "reload sent a redirected lookup")
            require("link" in rows(run)[-1].lower(), "missing link refusal")
            command(run, "w!")
            time.sleep(0.15)
            require(target.read_text() == "OUTSIDE-RELOAD\n", "redirected write")
        finally:
            original.unlink()
            backup.rename(original)
        command(run, "e!")
        n = latest(root, run, c, path, prior)
        respond(root, n, result=c["symbols"][path])
        shown(run, "paint", "paint" if shared else "scale")
        require("OUTSIDE-RELOAD" not in str(wire(root)), "redirected text retained")
    return name


def review(exe, vm, name):
    if name in PRIVATE:
        return protected_read(exe, vm, name)
    c = case(name, "split" if name.startswith("reload") else "vsplit", same=name == "reload-shared")
    with opened(exe, c, vm) as (root, run):
        activate(root, run, c)
        divide(run, c)
        if not c["same"]:
            request(root, run, 2, OTHER)
            serve(root, run, c, 2)
        if name.startswith("reload"):
            send(run, "8j")
            wait(run, lambda s: s[11].endswith(" free" if c["same"] else " task"))
            focus(run)
            send(run, "2j9l")
            wait(run, lambda s: s[0].endswith(" draw"))
            prior = len(requests(root))
            command(run, "e!")
            time.sleep(0.25)
            if vm:
                request(root, run, prior, FIRST)
            serve(root, run, c, prior)
            wait(run, lambda s: s[0].endswith(" draw") and s[-2].endswith(" 3:10 [1/2]"))
            focus(run)
            wait(
                run,
                lambda s: s[11].endswith(" free" if c["same"] else " task")
                and s[-2].endswith(" 9:1 [2/2]"),
            )
        elif name.startswith("burst"):
            shown(run)
            closing = name == "burst-close"
            send(run, "2j9l" + "jjjkkk" * 5 + (":close\r" if closing else ":bn\r"))
            if closing:
                single(run)
            else:
                shown(run, "paint", "paint")
            send(run, "2j9l")
            if closing:
                single(run, "draw")
            else:
                shown(run, "paint", "draw")
        else:
            shown(run)
            send(run, "2j9l")
            shown(run, right="move")
            prior = len(requests(root))
            send(run, "dd")
            request(root, run, prior, OTHER)
            time.sleep(0.18)
            for i in range(prior, len(requests(root))):
                respond(root, i, error=dict(code=-32603, message="SECRET"))
            time.sleep(0.22)
            send(run, "gg")
            wait(run, lambda s: s[-2].endswith(" 1:11 [2/2]"))
            require("fn move" not in str(rows(run)), "deletion not reflected in the document")
            shown(run, right="move")
            require("SECRET" not in str(rows(run)), "raw error displayed")
    return name


def journey(exe, vm, name):
    c = case(name, "split", same=name.endswith("shared"))
    with opened(exe, c, vm) as (root, run):
        activate(root, run, c)
        divide(run, c)
        if not c["same"]:
            request(root, run, 2, OTHER)
            serve(root, run, c, 2)
        wait(run, lambda s: s[11].endswith(" paint" if c["same"] else " scale"))
        images = [frame(run, c)]
        if name.startswith("close"):
            if name == "close-sibling":
                focus(run)
            command(run, "close")
        elif name == "cached-return":
            command(run, "bn")
            images.append(frame(run, c))
            command(run, "bp")
        else:
            left = name == "save-left"
            if left:
                focus(run)
            path = FIRST if left or c["same"] else OTHER
            old = len(requests(root))
            if name.startswith("save"):
                command(run, "w")
            else:
                send(run, "iZ<Esc>")
            request(root, run, old, path)
            images.append(frame(run, c))
            for i in range(old, len(requests(root))):
                if name == "sibling-error":
                    respond(root, i, error=dict(code=-32001, message="private"))
                else:
                    value = [] if "empty" in name else [sym("fresh")]
                    respond(root, i, result=value)
        images.append(frame(run, c))
        return dict(name=name, frames=images)


def render(exe, vm):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda n: journey(exe, vm, n), RENDER))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    result = {}
    original = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        screens = render(exe, vm)
        if original is None:
            original = screens
        compare(original, screens)
        result[mode] = [c["name"] for c in screens]
        with ThreadPoolExecutor(max_workers=3) as pool:
            result[mode].extend(
                pool.map(lambda n: review(exe, vm, n), CHECKS + (PRIVATE if vm else []))
            )
        if vm:
            with ThreadPoolExecutor(max_workers=3) as pool:
                result[mode].extend(pool.map(lambda n: transport(exe, vm, n), TRANSPORT))
        print(mode, len(result[mode]), "review outcomes passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(result, indent=2) + "\n")
