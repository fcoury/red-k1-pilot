"""Native tests of focus, hit regions, expiry, authorization and child failure."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_press import WORK, ROOT, host, fixed, verify, require, environment
from reference_press import (
    HERE,
    PLUGIN,
    install,
    launch,
    start,
    end,
    opened,
    command,
    wait,
    rows,
    keys,
    send,
    focus,
    pane,
    request,
    requests,
    respond,
    activate,
    serve,
    prepare,
    divide,
    mouse,
    point,
    resize,
)
from cases_press import press, FIRST, OTHER, cells, sym, region
from live_scopes import assert_tracked, latest, events

BAD = [
    "wrong-id",
    "foreign",
    "alias",
    "outside-path",
    "uri",
    "direction",
    "split-request",
    "column",
    "line",
    "wrong-symbol",
    "wrong-type",
    "negative",
    "overflow",
    "bytes",
    "no-encoding",
    "effects",
    "ordinary",
    "call",
    "missing",
    "crash",
    "orphan",
    "unsolicited",
]
HELD = [
    "hold-move",
    "hold-edit",
    "hold-focus",
    "hold-return",
    "hold-switch",
    "hold-close",
    "hold-reopen",
    "hold-resize",
    "hold-resize-back",
    "hold-small",
    "hold-short",
    "hold-command",
    "hold-timeout",
    "hold-save",
    "hold-file",
    "hold-reload",
    "hold-unload",
]
SWAPPED = ["swap-id", "swap-label", "swap-duplicate"]
RELAY = (
    BAD
    + HELD
    + SWAPPED
    + ["declined", "delivered", "read-only", "old-trail", "empty-trail", "dirty-stale"]
)
REPORTS = {
    "release": "<0;32;12m",
    "right": "<2;32;12M",
    "middle": "<1;32;12M",
    "drag": "<32;32;12M",
    "wheel": "<64;32;12M",
    "move": "<35;32;12M",
    "zero": "<0;0;12M",
    "row-zero": "<0;32;0M",
    "no-column": "<0;;12M",
    "no-row": "<0;32;M",
    "too-wide": "<0;81;12M",
    "wrong-row": "<0;32;13M",
    "extra": "<0;32;12;0M",
    "negative-row": "<0;32;-1M",
    "oversize": "<0;32;" + "9" * 65 + "M",
    "bottom": "<0;32;24M",
    "unknown": "<128;32;12M",
    "bad-final": "<0;32;12P",
    "non-sgr": "0;32;12M",
    "divider": "<0;32;11M",
    "content": "<0;32;10M",
    "last-content": "<0;32;22M",
}
LIFE = [
    "flags",
    "demo",
    "no-server",
    "disabled",
    "unsupported",
    "outside",
    "later",
    "single",
    "after-close",
    "after-close-same",
    "after-close-first",
    "after-close-second",
    "pending",
    "edited",
    "undo",
    "reload-file",
    "reload",
    "failed-reload",
    "unload",
    "vertical-divider",
    "right-edge",
    "last-left",
    "clipped",
    "narrow-stack",
    "rapid",
    "reverse",
    "same-names",
    "split-resize",
    "theme",
    "command",
    "partial",
    "split-removed",
    "fragment-before",
    "fragment-during",
    "shared-undo",
    "shared-reload",
    "shared-rapid",
    "renamed",
    "empty",
    "fresh",
    "no-extra",
]
ALL = RELAY + list(REPORTS) + LIFE
ACTION = "window_bar:action:barbecue"


def raw(run, report):
    run("send-keys", "-t", "pilot", "-H", *(f"{b:02x}" for b in report.encode()))


def position(s, where, which):
    return s[-2].endswith(" " + where + (f" [{which}/2]" if which else ""))


def left(run):
    wait(run, lambda s: position(s, "6:10", 1))


def at(run, where="4:13", which=2, delay=0.18):
    time.sleep(delay)
    s = rows(run)
    require(
        position(s, where, which) and "FORGED" not in str(s),
        f"expected {where} in {which}, got {s[-2:]}",
    )


def setup(root, run, c):
    prepare(root, run, c)
    left(run)
    y = 0 if c["axis"] == "vsplit" else 11
    label = c["symbols"][FIRST if c["same"] else OTHER][0]["children"][0]["children"][0]["name"]
    s = wait(run, lambda s: s[y].endswith(" " + label))
    return point(s, c)


def jump(run, xy, dest="2:12", which=2):
    mouse(run, *xy)
    wait(run, lambda s: position(s, dest, which))
    mouse(run, *xy, suffix="m")


def relay(exe, vm, name):
    c = press(name, "split")
    if name == "swap-duplicate":
        c["symbols"][OTHER][1]["name"] = "Pen"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        gate = Path(d)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_press.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(worker=str(vm), scenario=name)))

        def modify(root, args):
            if name == "read-only":
                del args[-2:]

        with opened(exe, c, peer, modify=modify) as (root, run):
            if name == "unsolicited":
                activate(root, run, c)
                divide(run, c)
                wait(run, lambda s: "mod paint" in s[0] and "mod scale" in s[11])
                at(run, "1:1")
                return
            if name in SWAPPED:
                prepare(root, run, c)
                wait(run, lambda s: s[11].endswith(" move"))
                xy = (32, 12)
            else:
                xy = setup(root, run, c)

            def actions():
                return [
                    m
                    for m in map(json.loads, (gate / "trace").read_text().splitlines())
                    if m.get("name") == ACTION
                ]

            if name in ("old-trail", "empty-trail", "dirty-stale"):
                focus(run)
                wait(run, lambda s: position(s, "4:13", 2))
                previous = len(requests(root))
                send(run, "iZ<Esc>")
                n = latest(root, run, c, OTHER, previous)
                if name == "old-trail":
                    respond(root, n, error=dict(code=-32000, message="unavailable"))
                if name == "empty-trail":
                    respond(root, n, result=[])
                time.sleep(0.24)
                mouse(run, *xy)
                at(run)
                require(not actions(), "stale press dispatched")
                return
            mouse(run, *xy)
            if name == "read-only":
                at(run, "6:10", 1)
                require(not actions(), "read-only dispatch")
                return
            if name in SWAPPED:
                time.sleep(0.32)
                require(not actions() and not position(rows(run), "9:4", 2), "forged bar navigated")
                return
            wait(run, lambda s: (gate / "seen").exists())
            routed = actions()
            require(len(routed) == 1, "expected one targeted press")
            msg = routed[0]
            require(
                msg["payload"] == dict(window_id=1, segment_id="symbol:root:0:scale:0:Pen"),
                "bad action payload",
            )
            snapshot = msg["breadcrumbs"]
            require(
                snapshot["window"]["window_id"] == 1
                and snapshot["window"]["buffer_index"] == 1
                and snapshot["sibling"]["window_id"] == 0
                and snapshot["sibling"]["buffer_index"] == 0,
                "missing focus switch",
            )
            require(
                set(snapshot["symbol_buffers"]) == {0, 1} and "split_jumps" not in snapshot,
                "bad grant scope",
            )
            if name == "delivered":
                wait(run, lambda s: position(s, "2:12", 2) and s[11].endswith(" Pen"))
                return
            if name in HELD:
                wait(run, lambda s: (gate / "waiting").exists())
                at(run, delay=0.04)
                if name == "hold-move":
                    send(run, "h")
                if name == "hold-edit":
                    send(run, "iZ<Esc>")
                if name == "hold-focus":
                    focus(run)
                if name == "hold-return":
                    focus(run)
                    left(run)
                    focus(run)
                if name == "hold-switch":
                    command(run, "bn")
                if name in ("hold-close", "hold-reopen"):
                    command(run, "close")
                if name == "hold-reopen":
                    command(run, "split " + OTHER)
                if name == "hold-resize":
                    resize(run, 63, 21)
                if name == "hold-resize-back":
                    resize(run, 74, 24)
                    resize(run, 80, 24)
                if name in ("hold-small", "hold-short"):
                    w, h = ("35", "24") if name == "hold-small" else ("80", "8")
                    run("resize-window", "-t", "pilot", "-x", w, "-y", h)
                    wait(run, lambda s: "Resize" in str(s))
                if name == "hold-command":
                    send(run, ":")
                if name == "hold-save":
                    command(run, "w")
                if name == "hold-file":
                    command(run, "e!")
                if name == "hold-unload":
                    command(run, "plugin-unload barbecue")
                if name == "hold-reload":
                    command(run, "plugin-reload barbecue")
                if name == "hold-timeout":
                    wait(run, lambda s: "mod paint" in s[0], seconds=7)
                time.sleep(0.18)
                (gate / "release").touch()
                time.sleep(0.25)
                if name in ("hold-small", "hold-short"):
                    resize(run, 80, 24)
                if name == "hold-command":
                    keys(run, ["Escape"])
                if name == "hold-move":
                    return at(run, "4:12")
                if name == "hold-focus":
                    return at(run, "6:10", 1)
                if name == "hold-close":
                    return at(run, "6:10", 0)
                if name in ("hold-switch", "hold-reopen"):
                    s = rows(run)
                    require(
                        not position(s, "2:12", 2) and not position(s, "2:12", 1),
                        "jump crossed visit",
                    )
                    return
            at(run, delay=0.25)
            if name == "declined":
                require(rows(run)[11].endswith(" move"), "declining retired plugin")
            if name in BAD:
                require("FORGED" not in str(rows(run)), "unexpected effect")


def invalid(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        _, base = install(root, press("args"), vm)
        flag = base[-2:]
        for args in [
            flag,
            base + flag,
            base[:-1],
            base[:-1] + ["other"],
            base[:-1] + ["barbecue/Act"],
            base[:2] + base[4:],
            base[2:],
            base[:4] + base[6:],
            base[:6] + base[8:],
            base[:8] + base[10:],
            base + ["--grant-breadcrumb-jumps", "barbecue"],
            base + ["--grant-breadcrumb-symbols", "barbecue"],
        ]:
            check = subprocess.run(
                [exe, *args],
                cwd=root,
                env=environment(root),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(
                check.returncode != 0
                and b"Red K1:" in check.stdout + check.stderr
                and b"terminal" not in check.stderr.lower(),
                "invalid grant",
            )


def demo(exe, vm):
    sample = runpy.run_path(str(ROOT / "examples/split-jumps/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        sample["prepare"](root)
        with launch(exe, root, sample["command"](root, exe, vm)[1:]) as run:
            start(run)
            wait(run, lambda s: s[0].endswith(" canvas"))
            send(run, "11G")
            wait(run, lambda s: s[0].endswith(" clear"))
            command(run, "split src/palette.rs")
            wait(run, lambda s: s[11].endswith(" palette"))
            send(run, "7G")
            wait(run, lambda s: s[11].endswith(" blend"))
            jump(run, (33, 1), "4:10", 1)
            wait(run, lambda s: s[0].endswith(" Brush") and s[11].endswith(" blend"))
            jump(run, (35, 12), "4:10", 2)
            wait(run, lambda s: s[0].endswith(" Brush") and s[11].endswith(" Color"))
            end(run)
        for path, source in sample["FILES"].items():
            require((root / path).read_text() == source, "demo changed")


def life(exe, vm, name):
    if name == "flags":
        return invalid(exe, vm)
    if name == "demo":
        return demo(exe, vm)
    axis = (
        "vsplit"
        if name in ("vertical-divider", "last-left", "right-edge", "clipped", "split-resize")
        else "split"
    )
    same = name in ("after-close-same", "shared-undo", "shared-rapid", "shared-reload")
    c = press(
        name,
        axis,
        same=same,
        options="enabled=false" if name == "disabled" else "",
        width=49 if name == "clipped" else 80,
    )
    if name == "same-names":
        c = press(name, axis, other=("paint", "Box", "draw", "size", "free"))
        p = c["symbols"][OTHER][0]["children"][0]
        p["selectionRange"] = region((1, 9), (1, 10))

    def modify(root, args):
        if name == "outside":
            args += ["--root", "src"]
        if name == "later":
            (root / "extra.rs").write_text("fn secret() {}\n")
        if name == "no-server":
            del args[10:12]
        if name == "unsupported":
            (root / "unsupported").touch()
        if name == "theme":
            (root / "colors.lua").write_bytes((PLUGIN.parent / "theme_browser.lua").read_bytes())
            args[:0] = ["--plugin", "colors.lua"]

    with opened(exe, c, vm, modify=modify) as (root, run):
        if name in ("no-server", "disabled", "unsupported", "later", "outside"):
            if name in ("later", "outside"):
                activate(root, run, c)
            command(run, "split " + ("extra.rs" if name == "later" else OTHER))
            wait(run, lambda s: "[2/2]" in s[-2])
            time.sleep(0.29)
            if name != "disabled":
                wait(run, lambda s: ".rs" in s[11])
            mouse(run, 32, 12)
            at(run, "1:1", 2)
            if name in ("later", "outside"):
                assert_tracked(root, [FIRST])
                require(
                    all(
                        m["params"]["textDocument"]["uri"] == (root / FIRST).as_uri()
                        for m in requests(root)
                    ),
                    "ungranted document",
                )
            else:
                require(not requests(root), "unexpected outline")
            return
        if name == "single":
            activate(root, run, c)
            send(run, "3j12l")
            wait(run, lambda s: s[0].endswith(" draw"))
            jump(run, (32, 1), which=0)
            return
        if name == "pending":
            activate(root, run, c)
            divide(run, c)
            request(root, run, 2, OTHER)
            focus(run)
            wait(run, lambda s: "[1/2]" in s[-2] and s[11].endswith("scale.rs"))
            mouse(run, 32, 12)
            at(run, "1:1")
            serve(root, run, c, 2)
            wait(run, lambda s: s[11].endswith(" scale"))
            at(run, "1:1")
            return
        xy = setup(root, run, c)
        n = len(requests(root))
        if name in REPORTS:
            raw(run, "\x1b[" + REPORTS[name])
            at(run, "6:10", 1)
            send(run, "h")
            wait(run, lambda s: position(s, "6:9", 1))
            return
        if name in ("vertical-divider", "last-left", "right-edge"):
            if name == "vertical-divider":
                mouse(run, 40)
                at(run, "6:10", 1)
            elif name == "last-left":
                jump(run, (39, 1), "6:12", 1)
            else:
                jump(run, (80, 1), "3:12", 2)
            return
        if name == "clipped":
            mouse(run, 26)
            at(run)
            pane(run, 0)
            jump(run, xy)
            return
        if name == "command":
            send(run, ":")
            wait(run, lambda s: s[-1].strip() == ":")
            mouse(run, *xy)
            at(run, "6:10", 1)
            keys(run, ["Escape"])
            return
        if name == "theme":
            command(run, "ThemeBrowser")
            wait(run, lambda s: "Themes" in str(s))
            mouse(run, *xy)
            at(run, "6:10", 1)
            keys(run, ["Escape"])
            return
        if name in ("partial", "fragment-before", "fragment-during", "split-removed"):
            prefix = "\x1b[<0;32;12"
            if name == "partial":
                raw(run, prefix)
                time.sleep(0.18)
                raw(run, "M")
                wait(run, lambda s: position(s, "2:12", 2))
                return
            if name == "split-removed":
                command(run, "close")
                wait(run, lambda s: s[0].endswith(" move"))
                mouse(run, *xy)
                at(run, "4:13", 0)
                return
            if name == "fragment-before":
                raw(run, prefix)
                time.sleep(0.15)
            run("resize-window", "-t", "pilot", "-x", "39", "-y", "24")
            wait(run, lambda s: "Resize" in str(s))
            if name == "fragment-during":
                raw(run, prefix)
                time.sleep(0.15)
            resize(run, 80, 24)
            wait(run, lambda s: s[11].endswith(" move"))
            raw(run, "M")
            at(run, "6:10", 1)
            jump(run, xy)
            return
        if name in ("split-resize", "narrow-stack"):
            resize(run, 62, 19)
            time.sleep(0.25)
            wait(run, lambda s: any("move" in line for line in s))
            jump(run, point(rows(run), c))
            return
        if name.startswith("after-close"):
            first = name == "after-close-first"
            if first:
                focus(run)
            command(run, "close")
            wait(
                run,
                lambda s: position(s, "6:10" if first else "4:13", 0)
                and s[0].endswith(" size" if first else " draw" if same else " move"),
            )
            jump(run, (32, 1), which=0)
            return
        if name in ("rapid", "shared-rapid"):
            raw(run, f"\x1b[<0;{xy[0]};{xy[1]}M\x1b[<0;{xy[0]};{xy[1]}m")
            wait(run, lambda s: position(s, "2:12", 2))
            require(len(requests(root)) == n, "motion caused new lookup")
            return
        if name == "same-names":
            jump(run, xy, "2:10")
            return
        if name in ("reverse", "no-extra"):
            jump(run, xy)
            wait(run, lambda s: s[11].endswith(" Pen"))
            jump(run, (32, 1), which=1)
            at(run, "2:12", 1)
            require(
                len(requests(root)) == n
                and len(events(root, "didOpen")) == 2
                and not events(root, "didClose"),
                "new request or churn",
            )
            return
        if name == "unload":
            command(run, "plugin-unload barbecue")
            wait(run, lambda s: "Unloaded" in s[-1] and "mod paint" in s[0])
            mouse(run, *xy)
            at(run, "6:10", 1)
            return
        if name == "failed-reload":
            (root / "barbecue.lua").write_text("oops =")
            command(run, "plugin-reload barbecue")
            wait(run, lambda s: "failed" in s[-1].lower())
            jump(run, xy)
            return
        if name == "reload":
            command(run, "plugin-reload barbecue")
            wait(run, lambda s: "Loaded" in s[-1])
            latest(root, run, c, OTHER, n)
            serve(root, run, c, n)
            wait(run, lambda s: s[11].endswith(" move") and s[0].endswith(" size"))
            jump(run, xy)
            return
        focus(run)
        wait(run, lambda s: position(s, "4:13", 2))
        if name == "renamed":
            command(run, "w renamed.rs")
            wait(run, lambda s: s[11].endswith("renamed.rs"))
            mouse(run, *xy)
            at(run)
            assert_tracked(root, [FIRST, OTHER])
            return
        path = FIRST if same else OTHER
        if name in ("reload-file", "shared-reload"):
            command(run, "e!")
        else:
            send(run, "iZ<Esc>")
        i = latest(root, run, c, path, n)
        mouse(run, *xy)
        at(run)
        data = c["symbols"][path]
        if name == "empty":
            respond(root, i, result=[])
            time.sleep(0.22)
            mouse(run, *xy)
            at(run)
            return
        if name == "fresh":
            data[0]["children"][0]["selectionRange"] = region((1, 8), (1, 9))
        respond(root, i, result=data)
        wait(run, lambda s: (root / f"sent-{i}").exists())
        time.sleep(0.24)
        pane(run, 0)
        left(run)
        time.sleep(0.15)
        jump(run, xy, "2:9" if name == "fresh" else "2:12")
        if name in ("edited", "undo", "shared-undo"):
            require("[+]" in rows(run)[-2], "jump changed dirty state")
            if name != "edited":
                send(run, "u")
                wait(run, lambda s: "[+]" not in s[-2] and "Zwork" not in str(s))


def check(exe, vm, name):
    try:
        (relay if name in RELAY else life)(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(name) from exc
    return name


if __name__ == "__main__":
    fixed()
    data = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(data)
    require(len(ALL) == len(set(ALL)), "duplicate case")
    results = {}
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(
                pool.map(lambda name: check(host.program(m), host.worker(m), name), ALL)
            )
        print(m, len(ALL), "pane click, grant and invalidation checks passed", flush=True)
    verify(data)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
