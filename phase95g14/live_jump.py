"""Exercise mouse input, scoped authority, invalidation and worker teardown."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_jump import WORK, ROOT, host, fixed, verify, require, environment
from reference_jump import (
    HERE,
    PLUGIN,
    opened,
    install,
    launch,
    start,
    end,
    command,
    ready,
    request,
    respond,
    pair,
    wait,
    rows,
    keys,
    send,
    mouse,
)
from cases_jump import aim, PATH, DOC, tree, sym, region, cells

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
    "hold-switch",
    "hold-split",
    "hold-unload",
    "hold-resize",
    "hold-small",
    "hold-short",
    "hold-return",
    "hold-cancel",
    "hold-away-back",
    "hold-command",
    "hold-reload",
    "hold-timeout",
]
SWAPPED = ["swap-id", "swap-name", "swap-duplicate"]
RELAY = (
    BAD
    + HELD
    + SWAPPED
    + ["declined", "delivered", "no-grant", "stale-edit", "stale-save", "empty-fallback"]
)
REPORTS = {
    "release": "<0;32;1m",
    "right": "<2;32;1M",
    "middle": "<1;32;1M",
    "drag": "<32;32;1M",
    "wheel": "<64;32;1M",
    "move": "<35;32;1M",
    "no-row": "<0;32;M",
    "zero": "<0;0;1M",
    "no-column": "<0;;1M",
    "row-zero": "<0;32;0M",
    "row-two": "<0;32;2M",
    "extra": "<0;32;1;0M",
    "too-wide": "<0;9999999;1M",
    "huge": "<0;" + "1" * 75 + ";1M",
    "bottom": "<0;32;24M",
    "unknown": "<128;32;1M",
    "bad-final": "<0;32;1P",
    "non-sgr": "0;32;1M",
}
LIFE = [
    "grant",
    "file-only",
    "no-server",
    "disabled",
    "hidden",
    "scratch",
    "outside",
    "pending",
    "preview",
    "readonly",
    "renamed",
    "reloaded",
    "cached",
    "changed",
    "unload",
    "reload",
    "resize",
    "command",
    "picker",
    "split",
    "undo",
    "dirty",
    "motion",
    "back-to-back",
    "fragment",
    "fresh",
    "timeout",
    "empty",
    "changed-path",
    "small",
]
ALL = [*RELAY, *REPORTS, *LIFE]
ONE = aim("click")
OTHER = "src/other.rs"
TWO = dict(ONE, files={PATH: DOC, OTHER: DOC})
ACTION = "window_bar:action:barbecue"


def sent(run, text):
    run("send-keys", "-t", "pilot", "-H", *(f"{b:02x}" for b in text.encode()))


def at(run, pos, delay=0.18):
    time.sleep(delay)
    s = rows(run)
    require(s[-2].endswith(" " + pos) and "FORGED" not in str(s), f"expected {pos}, saw {s[-2:]}")


def paint(root, run):
    ready(root, run, TWO)
    wait(run, lambda s: s[0].endswith(" draw") and s[-2].endswith(" 4:13"))


def jump(run, pos="2:12", x=32):
    mouse(run, x)
    wait(run, lambda s: s[-2].endswith(" " + pos))
    mouse(run, x, suffix="m")


def relay(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        gate = Path(d)
        peer = gate / "relay"
        peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "peer_jump.py").read_text())
        peer.chmod(0o700)
        (gate / "control").write_text(json.dumps(dict(scenario=name, worker=str(vm))))

        def setup(root, args):
            if name == "no-grant":
                del args[-2:]

        with opened(exe, TWO, peer, modify=setup) as (root, run):
            if name == "unsolicited":
                pair(root, run, TWO)
                respond(root, 1, result=TWO["symbols"])
                wait(run, lambda s: "failed" in s[-1].lower() and "mod paint" in s[0])
                at(run, "1:1")
                return
            if name in SWAPPED:
                c = aim(name, label="draw")
                if name == "swap-duplicate":
                    c["symbols"][1]["name"] = "Box"
                ready(root, run, c)
                wait(run, lambda s: s[0].endswith(" draw") and s[-2].endswith(" 4:13"))
                mouse(run, 32)
                at(run, "4:13", 0.28)
                require(not (gate / "seen").exists(), "forged label enabled a jump")
                return
            paint(root, run)

            def events():
                return [
                    v
                    for line in (gate / "trace").read_text().splitlines()
                    if (v := json.loads(line)).get("name") == ACTION
                ]

            if name in ("stale-edit", "stale-save", "empty-fallback"):
                if name == "stale-save":
                    command(run, "w")
                else:
                    send(run, "iZ<Esc>")
                request(root, run, 2)
                if name == "empty-fallback":
                    respond(root, 2, result=[])
                    wait(run, lambda s: (root / "sent-2").exists())
                    time.sleep(0.22)
                mouse(run, 32)
                at(run, "4:13")
                require(not events(), "stale action escaped")
                return
            mouse(run, 32)
            if name == "no-grant":
                at(run, "4:13")
                require(not events(), "unexpected action")
                return
            wait(run, lambda s: (gate / "seen").exists())
            click = events()
            require(
                len(click) == 1
                and click[0]["payload"]
                == dict(
                    window_id=click[0]["breadcrumbs"]["window"]["window_id"],
                    segment_id="symbol:root:0:paint:0:Box",
                ),
                "wrong press payload",
            )
            if name == "delivered":
                wait(run, lambda s: s[-2].endswith(" 2:12") and s[0].endswith(" Box"))
                return
            if name in HELD:
                wait(run, lambda s: (gate / "waiting").exists())
                if name == "hold-move":
                    send(run, "j")
                if name == "hold-edit":
                    send(run, "iZ<Esc>")
                if name == "hold-command":
                    send(run, ":")
                if name == "hold-return":
                    send(run, "hl")
                if name == "hold-cancel":
                    send(run, ":")
                    wait(run, lambda s: s[-1].strip() == ":")
                    keys(run, ["Escape"])
                if name == "hold-switch":
                    command(run, "bn")
                if name == "hold-split":
                    command(run, "vsplit")
                if name == "hold-away-back":
                    command(run, "bn")
                    command(run, "bp")
                if name == "hold-unload":
                    command(run, "plugin-unload barbecue")
                if name == "hold-reload":
                    command(run, "plugin-reload barbecue")
                if name == "hold-resize":
                    run("resize-window", "-t", "pilot", "-x", "60", "-y", "24")
                if name in ("hold-small", "hold-short"):
                    width, height = ("35", "24") if name == "hold-small" else ("80", "8")
                    run("resize-window", "-t", "pilot", "-x", width, "-y", height)
                    wait(run, lambda s: "Resize" in str(s))
                if name == "hold-timeout":
                    wait(run, lambda s: "mod paint" in s[0], seconds=6)
                time.sleep(0.22)
                (gate / "release").touch()
                time.sleep(0.28)
                if name in ("hold-small", "hold-short"):
                    run("resize-window", "-t", "pilot", "-x", "80", "-y", "24")
                    wait(run, lambda s: "paint.rs" in s[0])
                if name == "hold-command":
                    keys(run, ["Escape"])
                if name == "hold-split":
                    command(run, "close")
                if name == "hold-move":
                    wait(run, lambda s: s[-2].endswith(" 5:9"))
                    return
                if name == "hold-switch":
                    wait(run, lambda s: "other.rs" in s[-2])
                    at(run, "1:1")
                    return
            at(run, "4:13", 0.25)
            if name == "declined":
                require(rows(run)[0].endswith(" draw"), "decline retired the bar")


def bad_flags(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        _, flags = install(root, ONE, vm)
        grant = ["--grant-breadcrumb-jumps", "barbecue"]
        for args in [
            flags + grant + grant,
            flags + grant[:1],
            flags + grant[:1] + ["other"],
            flags + grant[:1] + ["barbecue/Action"],
            flags[:6] + grant,
            flags[:4] + grant,
            flags[:2] + flags[4:] + grant,
            flags[2:] + grant,
            grant,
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
                p.returncode != 0 and b"Red K1:" in p.stdout + p.stderr, "malformed grant accepted"
            )


def preview(exe, vm):
    demo = runpy.run_path(str(ROOT / "examples/breadcrumb-jumps/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        with launch(exe, root, demo["command"](root, exe, vm)[1:]) as run:
            start(run)
            wait(run, lambda s: s[0].endswith(" canvas"))
            for key, label, pos in [
                ("7G", "Brush", "4:10"),
                ("7G", "stroke", "5:16"),
                ("11G", "clear", "10:16"),
                ("7G", "canvas", "1:5"),
            ]:
                send(run, key)
                s = wait(run, lambda s: s[0].endswith(" clear" if key == "11G" else " stroke"))
                jump(run, pos, cells(s[0][: s[0].index(label)]) + 1)
            end(run)
        require((root / "src/scene.rs").read_text() == demo["SOURCE"], "example changed")


def trial(exe, vm, name):
    if name == "preview":
        return preview(exe, vm)
    if name == "grant":
        return bad_flags(exe, vm)
    c = aim(
        name, options={"disabled": "enabled=false", "hidden": "show_symbols=false"}.get(name, "")
    )
    c["files"] = TWO["files"] if name == "cached" else {} if name == "scratch" else c["files"]

    def config(root, args):
        if name == "file-only":
            del args[-2:]
            del args[6:8]
        if name == "readonly":
            del args[-2:]
        if name == "no-server":
            del args[8:10]
        if name == "outside":
            (root / "other").mkdir()
            args.extend(["--root", "other"])
        if name == "picker":
            (root / "colors.lua").write_bytes((PLUGIN.parent / "theme_browser.lua").read_bytes())
            args[:0] = ["--plugin", "colors.lua"]

    with opened(exe, c, vm, modify=config) as (root, run):
        if name in ("no-server", "file-only", "scratch", "outside", "disabled", "hidden"):
            time.sleep(0.27)
            mouse(run, 12)
            at(run, "1:1")
            require(not (root / "request-0").exists(), "unexpected outline")
            return
        if name == "pending":
            pair(root, run, c)
            mouse(run, 32)
            at(run, "1:1")
            return
        paint(root, run)
        if name in REPORTS:
            sent(run, "\x1b[" + REPORTS[name])
            at(run, "4:13")
            send(run, "h")
            wait(run, lambda s: s[-2].endswith(" 4:12"))
            return
        if name == "fragment":
            sent(run, "\x1b[<0;3")
            sent(run, "2;1M")
            wait(run, lambda s: s[-2].endswith(" 2:12"))
            return
        if name == "readonly":
            mouse(run, 32)
            at(run, "4:13")
            return
        if name == "motion":
            send(run, "2j")
            wait(run, lambda s: s[0].endswith(" size"))
            jump(run)
            return
        if name == "back-to-back":
            sent(run, "\x1b[<0;32;1M\x1b[<0;32;1m")
            wait(run, lambda s: s[-2].endswith(" 2:12"))
            require(not (root / "request-2").exists(), "duplicate request")
            return
        if name in ("renamed", "changed-path"):
            (root / "lib").mkdir()
            dest = "lib/paint.rs" if name == "renamed" else "lib/new.rs"
            command(run, "w " + dest)
            request(root, run, 2, dest)
            wait(run, lambda s: "lib" in s[0] and "draw" not in s[0])
            mouse(run, 32)
            at(run, "4:13")
            respond(root, 2, result=c["symbols"])
            s = wait(run, lambda s: s[0].endswith(" draw"))
            jump(run, x=cells(s[0][: s[0].index("Box")]) + 1)
            require((root / dest).read_text() == DOC, "unexpected saved bytes")
            return
        if name == "cached":
            command(run, "bn")
            request(root, run, 2, OTHER)
            respond(root, 2, result=[sym("second")])
            wait(run, lambda s: s[0].endswith(" second"))
            command(run, "bp")
            wait(run, lambda s: s[0].endswith(" draw"))
            jump(run)
            return
        if name in ("small", "resize"):
            run("resize-window", "-t", "pilot", "-x", "39" if name == "small" else "51", "-y", "24")
            if name == "small":
                wait(run, lambda s: "Resize" in str(s))
                mouse(run, 32)
                time.sleep(0.15)
            run("resize-window", "-t", "pilot", "-x", "79", "-y", "24")
            wait(run, lambda s: s[0].endswith(" draw"))
            at(run, "4:13")
            jump(run)
            return
        if name == "picker":
            command(run, "ThemeBrowser")
            wait(run, lambda s: "Themes" in str(s))
            mouse(run, 32)
            at(run, "4:13")
            keys(run, ["Escape"])
            return
        if name == "command":
            send(run, ":")
            wait(run, lambda s: s[-1].strip() == ":")
            mouse(run, 32)
            at(run, "4:13")
            keys(run, ["Escape"])
            return
        if name == "split":
            command(run, "vsplit")
            wait(run, lambda s: "mod paint" in s[0])
            mouse(run, 32)
            time.sleep(0.2)
            command(run, "close")
            at(run, "4:13")
            return
        if name == "unload":
            command(run, "plugin-unload barbecue")
            wait(run, lambda s: "Unloaded" in s[-1])
            mouse(run, 32)
            at(run, "4:13")
            return
        if name in ("reloaded", "reload"):
            command(run, "e!" if name == "reloaded" else "plugin-reload barbecue")
            request(root, run, 2)
            time.sleep(0.22)
            for i in range(2, len(list(root.glob("request-*")))):
                respond(root, i, result=c["symbols"])
            wait(run, lambda s: "paint" in s[0])
            send(run, "gg3j12l")
            wait(run, lambda s: s[0].endswith(" draw"))
            jump(run)
            return
        send(run, "iZ<Esc>")
        msg = request(root, run, 2)
        if name == "timeout":
            wait(run, lambda s: (root / f"cancel-{msg['id']}").exists(), seconds=7)
            mouse(run, 32)
            at(run, "4:13")
            return
        if name == "empty":
            respond(root, 2, result=[])
            time.sleep(0.25)
            mouse(run, 32)
            at(run, "4:13")
            return
        if name == "changed":
            respond(root, 2, result=[sym("replacement", (7, 0), (7, 1))])
            wait(run, lambda s: s[0].endswith("paint.rs"))
            mouse(run, 32)
            at(run, "4:13")
            return
        require(name in ("dirty", "undo", "fresh"), "missing scenario")
        data = c["symbols"]
        if name == "fresh":
            data[0]["children"][0]["selectionRange"] = region((1, 8), (1, 9))
        respond(root, 2, result=data)
        wait(run, lambda s: (root / "sent-2").exists())
        time.sleep(0.28)
        jump(run, "2:9" if name == "fresh" else "2:12")
        require("[+]" in rows(run)[-2], "jump lost edit")
        if name == "undo":
            send(run, "u")
            wait(run, lambda s: "[+]" not in s[-2] and "Zwork" not in str(s))


def check(exe, vm, name):
    try:
        (relay if name in RELAY else trial)(exe, vm, name)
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
    require(len(ALL) == len(set(ALL)), "duplicate cases")
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(ALL), "click, identity and lifecycle checks passed", flush=True)
    verify(receipt)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
