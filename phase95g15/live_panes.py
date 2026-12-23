"""Native split grants, row ownership, callback expiry and cleanup."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import sys
import subprocess
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panes import WORK, host, require, verify, fixed, environment
from reference_panes import (
    ROOT,
    HERE,
    PLUGIN,
    install,
    opened,
    launch,
    start,
    end,
    command,
    focus,
    send,
    keys,
    resize,
    rows,
    wait,
)
from cases_panes import FIRST, SECOND, case, body

BAD = [
    "request-id",
    "request",
    "jump",
    "action",
    "missing",
    "missing-active",
    "partial",
    "single-null",
    "swap",
    "duplicate-id",
    "wrong-id",
    "wrong-active",
    "wrong-document",
    "bad-active",
    "marker",
    "omitted",
    "symbol",
    "unknown",
    "duplicate",
    "control",
    "bidi",
    "bad-id",
    "large",
    "many",
    "color",
    "field",
    "effect",
    "crash",
    "orphan",
    "unsolicited",
]
HELD = [
    "hold-focus",
    "hold-close",
    "hold-switch",
    "hold-resize",
    "hold-fixed",
    "hold-resize-back",
    "hold-edit",
    "hold-reload",
    "hold-unload",
    "hold-return",
    "hold-reopen",
    "hold-timeout",
]
RELAY = BAD + HELD + ["metadata", "shared-metadata", "outside", "blank"]
LIFE = [
    "grant",
    "prior",
    "prior-symbol",
    "prior-jump",
    "demo",
    "reload",
    "failed-reload",
    "unload",
    "renamed",
    "renamed-shared",
    "reload-file",
    "focus-write",
    "outside-root",
    "disabled",
    "scratch",
    "edit",
    "repeat",
    "long",
    "min-size",
    "resize",
    "invalid-owner",
    "window-id",
    "hints-first",
    "bar-first",
    "hints-vertical",
    "theme",
    "theme-accept",
    "empty",
    "shared-close",
]
ALL = RELAY + LIFE
BASIC = case("pair")
LEFT = "lib   a.rs"
RIGHT = "docs   b.md"


def paired(run, other="b.md", label="a.rs"):
    return wait(
        run,
        lambda s: "│" in s[0]
        and label in s[0].split("│")[0]
        and other in s[0].split("│")[1]
        and "A_01" in s[1],
    )


def single(run, file="a.rs"):
    return wait(
        run,
        lambda s: file in s[0]
        and "│" not in s[0]
        and "[1/2]" not in s[-2]
        and "[2/2]" not in s[-2],
    )


def uncovered(run):
    wait(run, lambda s: "A_01" in s[0] and "B_01" in s[0] and "A_22" in s[21] and "B_22" in s[21])


def action(run, cmd, text):
    command(run, cmd)
    wait(run, lambda s: text.lower() in s[-1].lower())


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        gate = Path(folder)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_panes.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))

        def setup(root, flags):
            if name == "outside":
                flags += ["--root", "docs"]

        with opened(exe, BASIC, peer, modify=setup) as (root, run):
            single(run)
            if name == "unsolicited":
                send(run, "j")
                wait(run, lambda s: "A_01" in s[0] and s[-2].endswith(" 2:1"))
                return
            same = name == "shared-metadata"
            command(run, "vsplit" if same else "vsplit " + SECOND)
            wait(run, lambda s: (gate / "paired").exists())
            if name in BAD:
                uncovered(run)
                wait(run, lambda s: "[2/2]" in s[-2])
                time.sleep(0.15)
                require("a.rs" not in rows(run)[0], "invalid half-pair survived")
                return
            if name in HELD:
                wait(run, lambda s: (gate / "waiting").exists())
                if name == "hold-focus":
                    focus(run)
                if name == "hold-close":
                    command(run, "close")
                if name == "hold-switch":
                    command(run, "bn")
                if name == "hold-return":
                    focus(run)
                    wait(run, lambda s: "[1/2]" in s[-2])
                    focus(run)
                if name == "hold-reopen":
                    command(run, "close")
                    command(run, "vsplit " + SECOND)
                if name == "hold-unload":
                    command(run, "plugin-unload barbecue")
                if name == "hold-reload":
                    command(run, "plugin-reload barbecue")
                if name == "hold-resize":
                    resize(run, 65, 19)
                if name in ("hold-fixed", "hold-resize-back"):
                    # The focused right pane stays 40 columns wide.
                    resize(run, 81, 24)
                    if name == "hold-resize-back":
                        resize(run, 80, 24)
                if name == "hold-edit":
                    send(run, "iZ<Esc>")
                if name == "hold-timeout":
                    wait(run, lambda s: "failed" in s[-1].lower(), seconds=7)
                time.sleep(0.18)
                (gate / "release").touch()
                # Do not let a newer reply immediately hide a stale pair.
                time.sleep(0.21)
                require(
                    not any(t in str(rows(run)) for t in ["OBSOLETE", "RETIRED"]),
                    "stale intermediate frame",
                )
                (gate / "continue").touch()
                if name in ("hold-unload", "hold-timeout"):
                    uncovered(run)
                elif name == "hold-close":
                    single(run)
                else:
                    paired(run, "a.rs" if name == "hold-switch" else "b.md")
                time.sleep(0.16)
                require(not any(t in str(rows(run)) for t in ["OBSOLETE", "RETIRED"]), "stale pair")
                if name == "hold-edit":
                    require("[+]" in rows(run)[-2], "lost buffer edit")
                return
            if name == "blank":
                wait(
                    run,
                    lambda s: s[0] == " " * 39 + "│" + RIGHT and "A_01" in s[1] and "B_01" in s[1],
                )
                return
            s = paired(run, "a.rs" if same else "b.md")
            before = s[0]
            focus(run)
            wait(run, lambda s: "[1/2]" in s[-2] and s[0] == before)
            time.sleep(0.18)
            data = [json.loads(l) for l in (gate / "trace").read_text().splitlines()]
            projected = [m["breadcrumbs"] for m in data if "sibling" in m.get("breadcrumbs", {})]
            require(data[0]["breadcrumbs"]["split"] is True and projected, "no sibling metadata")
            require({v["window"]["window_id"] for v in projected} == {0, 1}, "focus lost identity")
            fields = {
                "window_id",
                "buffer_index",
                "document_id",
                "revision",
                "breadcrumb_components",
                "cursor",
            }
            for snapshot in projected:
                a, b = snapshot["window"], snapshot["sibling"]
                require(
                    a["window_id"] != b["window_id"] and set(a) == set(b) == fields, "window shape"
                )
                require((a["document_id"] == b["document_id"]) == same, "document mismatch")
                require(not ({"symbols", "jumps", "split"} & set(snapshot)), "grant leaked")
                for pane in (a, b):
                    require(set(pane["cursor"]) == {"x", "y", "lsp_character"}, "cursor shape")
                    if name == "outside":
                        require(
                            pane["breadcrumb_components"] in (["a.rs"], ["b.md"]),
                            "outside root disclosed",
                        )


def flags(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        _, base = install(root, BASIC, vm)
        extra = ["--grant-split-breadcrumbs", "barbecue"]
        for args in [
            extra,
            base[:4] + extra,
            base[:2] + base[4:] + extra,
            base[2:] + extra,
            base + extra + extra,
            base + extra[:1],
            base + extra[:1] + ["other"],
            base + extra[:1] + ["barbecue/Test"],
            base + extra + ["--grant-breadcrumb-symbols", "barbecue"],
            base
            + ["--grant-breadcrumb-symbols", "barbecue", "--grant-breadcrumb-jumps", "barbecue"]
            + extra,
        ]:
            p = subprocess.run(
                [exe, *args, "--check-config"],
                cwd=root,
                env=environment(root),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(
                p.returncode != 0 and b"Red K1:" in p.stdout + p.stderr, "invalid grant accepted"
            )


def demo(exe, vm):
    sample = runpy.run_path(str(ROOT / "examples/split-breadcrumbs/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        sample["prepare"](root)
        with launch(exe, root, sample["command"](root, exe, vm)[1:]) as run:
            start(run)
            single(run, "canvas.rs")
            command(run, "vsplit docs/notes.md")
            wait(
                run, lambda s: "canvas.rs" in s[0] and "notes.md" in s[0] and "Canvas notes" in s[1]
            )
            focus(run)
            wait(run, lambda s: "[1/2]" in s[-2])
            command(run, "close")
            single(run, "notes.md")
            end(run)
        for path, value in sample["FILES"].items():
            require((root / path).read_text() == value, "demo changed")


def hints(exe, vm, name):
    from reference_hints import request, respond
    from cases_hints import hint

    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, BASIC, vm)
        path = PLUGIN.parent / "inlay_hints.lua"
        (root / path.name).write_bytes(path.read_bytes())
        server = root / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g11/server.py").read_text()
        )
        server.chmod(0o700)
        args += ["--grant-split-breadcrumbs", "barbecue"]
        other = ["--plugin", path.name, "--grant-inlay-hints", "inlay_hints"]
        argv = other + args if name == "hints-first" else args + other
        with launch(exe, root, argv + ["--lsp", str(server), *BASIC["files"]], settings=cfg) as run:
            start(run)
            single(run)

            def last(file, endline, after=-1):
                def ready(s):
                    indices = [int(p.name.split("-")[1]) for p in root.glob("request-*")]
                    if not indices or max(indices) <= after:
                        return False
                    data = json.loads((root / f"request-{max(indices)}").read_bytes())["params"]
                    return (
                        data["textDocument"]["uri"] == (root / file).as_uri()
                        and data["range"]["end"]["line"] == endline
                    )

                wait(run, ready)
                idx = max(int(p.name.split("-")[1]) for p in root.glob("request-*"))
                region = request(root, run, idx, file)["params"]["range"]
                require(
                    region
                    == dict(start=dict(line=0, character=0), end=dict(line=endline, character=0)),
                    "incorrect hint range",
                )
                return idx

            original = last(FIRST, 21)
            vertical = name == "hints-vertical"
            command(run, ("vsplit " if vertical else "split ") + SECOND)
            wait(run, lambda s: "b.md" in s[0 if vertical else 11])
            index = last(SECOND, 21 if vertical else 10, original)
            respond(root, index, result=[hint("last", 20 if vertical else 9, 1)])
            wait(run, lambda s: "=> last" in s[21])
            respond(root, original, result=[hint("stale", 0, 1)])
            focus(run)
            index = last(FIRST, 21 if vertical else 9, index)
            respond(root, index, result=[hint("first", 0, 1)])
            wait(run, lambda s: "=> first" in s[1] and "stale" not in str(s))
            action(run, "plugin-unload barbecue", "Unloaded")
            last(FIRST, 22 if vertical else 10, index)
            end(run)


def life(exe, vm, name):
    if name == "grant":
        return flags(exe, vm)
    if name == "demo":
        return demo(exe, vm)
    if name in ("hints-first", "bar-first", "hints-vertical"):
        return hints(exe, vm, name)
    opt = {"disabled": "enabled=false", "empty": "show_file=false\nshow_directory=false"}.get(
        name, ""
    )
    c = case(name, options=opt)
    if name == "scratch":
        c["files"] = {}

    def setup(root, args):
        if name.startswith("prior"):
            del args[-2:]
            if name != "prior":
                args += ["--grant-breadcrumb-symbols", "barbecue"]
            if name == "prior-jump":
                args += ["--grant-breadcrumb-jumps", "barbecue"]
        if name == "outside-root":
            args += ["--root", "lib"]
        if name.startswith("theme"):
            (root / "colors.lua").write_bytes((PLUGIN.parent / "theme_browser.lua").read_bytes())
            args[:0] = ["--plugin", "colors.lua"]

    with opened(exe, c, vm, modify=setup) as (root, run):
        if name == "scratch":
            single(run, "[No Name]")
            command(run, "vsplit")
            wait(run, lambda s: s[0].count("[No Name]") == 2)
            return
        if name not in ("disabled", "empty"):
            single(run)
        same = name in ("renamed-shared", "shared-close")
        command(run, "vsplit" if same else "vsplit " + SECOND)
        if name.startswith("prior") or name == "disabled":
            uncovered(run)
            time.sleep(0.17)
            require("a.rs" not in rows(run)[0], "unexpected split grant")
            return
        if name == "empty":
            wait(run, lambda s: s[0].strip() == "│" and "A_01" in s[1] and "B_01" in s[1])
            return
        before = paired(run, "a.rs" if same else "b.md")[0]
        if name == "outside-root":
            require("docs" not in before and "lib" not in before, "leaked root")
            return
        if name == "reload":
            action(run, "plugin-reload barbecue", "Loaded barbecue")
            paired(run)
        elif name == "failed-reload":
            (root / "barbecue.lua").write_text("not =")
            action(run, "plugin-reload barbecue", "failed")
            focus(run)
            wait(run, lambda s: s[0] == before and "[1/2]" in s[-2])
        elif name == "unload":
            action(run, "plugin-unload barbecue", "Unloaded")
            uncovered(run)
        elif name == "invalid-owner":
            action(run, "plugin-unload barbecue", "Unloaded")
            action(run, "plugin-load barbecue.lua", "failed")
            uncovered(run)
        elif name in ("renamed", "renamed-shared", "focus-write"):
            if name == "focus-write":
                focus(run)
                wait(run, lambda s: "[1/2]" in s[-2])
            command(run, "w new.rs")
            if name == "renamed-shared":
                wait(run, lambda s: s[0].count("new.rs") == 2)
            elif name == "focus-write":
                paired(run, "b.md", "new.rs")
            else:
                paired(run, "new.rs", "a.rs")
            require(
                (root / "new.rs").read_text() == body("B" if name == "renamed" else "A"),
                "wrong save",
            )
        elif name == "reload-file":
            command(run, "e!")
            paired(run)
            wait(run, lambda s: "B_01" in s[1])
        elif name.startswith("theme"):
            command(run, "ThemeBrowser")
            wait(run, lambda s: "Themes" in str(s))
            keys(run, ["Down"])
            wait(run, lambda s: any("›" in r and "red-light" in r for r in s))
            require(rows(run)[0] == before, "theme changed labels")
            keys(run, ["Enter" if name == "theme-accept" else "Escape"])
            wait(run, lambda s: "Themes" not in str(s) and s[0] == before)
        elif name == "shared-close":
            send(run, "3j")
            focus(run)
            command(run, "close")
            wait(run, lambda s: s[-2].endswith(" 4:1") and s[0] == LEFT)
        elif name == "edit":
            send(run, "iZ<Esc>")
            wait(run, lambda s: "ZB_01" in s[1] and s[0] == before and "[+]" in s[-2])
            send(run, "u")
            wait(run, lambda s: s[0] == before and "[+]" not in s[-2] and "ZB_01" not in s[1])
        elif name == "long":
            send(run, "G")
            wait(run, lambda s: "B_45" in s[21] and "A_01" in s[1])
            focus(run)
            wait(run, lambda s: s[0] == before and "B_45" in s[21])
        elif name in ("resize", "min-size"):
            resize(run, 48, 10 if name == "min-size" else 24)
            paired(run)
            resize(run, 80, 24)
            wait(run, lambda s: s[0] == before and "B_21" in s[21])
        elif name in ("repeat", "window-id"):
            for i in range(5):
                if name == "window-id":
                    focus(run)
                command(run, "close")
                surviving = "b.md" if name == "window-id" and i % 2 == 0 else "a.rs"
                single(run, surviving)
                path = FIRST if surviving == "b.md" else SECOND
                command(run, "vsplit " + path)
                paired(run, Path(path).name, surviving)
        else:
            raise ValueError(name)


def check(exe, vm, name):
    try:
        (relay if name in RELAY else life)(exe, vm, name)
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
    require(len(ALL) == len(set(ALL)), "duplicate case")
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(ALL), "split grant, binding, viewport and lifecycle checks passed", flush=True)
    verify(receipt)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
