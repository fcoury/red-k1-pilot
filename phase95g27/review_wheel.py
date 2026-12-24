"""Check editor ownership and input boundaries using the real panel and terminal."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_wheel import WORK, host, verify, fixed, require, environment
from reference_wheel import (
    case,
    click,
    pair,
    wheel,
    packet,
    press,
    opened,
    observe,
    reveal,
    key,
    send,
    visible,
    rows,
    wait,
    history,
    picker_history,
    begin,
    export,
    raw,
    red,
    PROFILES,
    GRANT,
    TITLE,
    DOT,
    PLUGIN,
)
from live_activate import source, success, requests, relay, dismiss, close
from live_wheel import snapshot
import reference_press as bars
from live_press import setup as split_setup, jump as bar_jump


def combined(exe, vm, axis):
    c = bars.press("coexist", axis, width=179)

    def install(root, args):
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        (root / "shade.txt").write_text("shadelit09\n" * 40)
        (root / ".ignore").write_text("red/\n*.lua\n")
        args[2:2] = [
            "--plugin",
            "project_search.lua",
            "--grant-project-search",
            GRANT,
            "--grant-project-panel",
            GRANT,
        ]

    # Leave the location suffix visible inside the fixed 64-cell panel.
    with tempfile.TemporaryDirectory(prefix="rw", dir="/private/tmp") as tmp:
        root = Path(tmp)
        cfg, flags = bars.install(root, c, vm)
        install(root, flags)
        with bars.launch(exe, root, flags + list(c["files"]), settings=cfg) as run:
            bars.start(run)
            wait(run, lambda s: "Loaded barbecue" in s[-1])
            check_bars(root, run, c)
            bars.end(run)
        for path, body in c["files"].items():
            require((root / path).read_bytes() == body.encode(), "split file changed")


def check_bars(root, run, c):
    split_setup(root, run, c)
    p = case("mixed", width=179, query="shadelit09")
    reveal(run, p)
    press(run, 179, wheel())
    wait(run, lambda s: "shade.txt:4:1:" in s[1])
    press(run, 179, click(2))
    time.sleep(0.15)
    require("6:10 [1/2]" in rows(run)[-2], "mouse escaped to split")
    dismiss(run)
    time.sleep(0.22)
    xy = bars.point(rows(run), c)
    raw(run, f"\x1b[<65;{xy[0]};{xy[1]}M".encode())
    time.sleep(0.15)
    require(
        "6:10 [1/2]" in rows(run)[-2] and "shade.txt:4:1:" in rows(run)[1], "wheel triggered bar"
    )
    bar_jump(run, xy)
    require(TITLE in rows(run)[0], "bar click closed panel")
    press(run, 179, click(1))
    time.sleep(0.12)
    close(run)
    require("2:12 [2/2]" in rows(run)[-2], "panel click moved editor")


MODES = {
    "insert": b"i",
    "visual": b"v",
    "command-mode": b":",
    "search-mode": b"/",
    "pending-count": b"2",
    "pending-delete": b"d",
}
MARGINS = {
    "zero-step": (0, 3, 1, 1),
    "zero-margin": (3, 0, 4, 1),
    "one-row": (1, 2, 2, 3),
    "one-page": (21, 3, 22, 4),
    "huge-step": (500, 3, 24, 4),
    "huge-margin": (3, 500, 4, 11),
    "huge-both": (2147483647, 2147483647, 24, 11),
    "limit-64": (9223372036854775807, 3, 24, 4),
    "minus-zero": ("-0", 3, 1, 1),
    "positive": ("+1_0", 3, 11, 4),
}
CONTROL = "keep-center keep-margin move-old stay-bottom return keyboard-click edge title-up wheel-release header-release scroll-round-trip disabled-open".split()
COMMON = list(MODES) + list(MARGINS) + CONTROL + ["grow-zero", "grow-open", "waiting-g"]
BAD = {
    "negative": "-1",
    "float": "1.5",
    "bool": "true",
    "string": '"2"',
    "trailing": "2x",
    "blank": "",
    "overflow": "9223372036854775808",
    "overflow-u64": "18446744073709551616",
    "duplicate": "2\nmouse_scroll_lines=1",
    "quoted-duplicate": "1\n'mouse_scroll_lines'=0",
    "escaped-duplicate": '1\n"mouse\\u005fscroll_lines"=0',
    "invalid-leading": "00",
    "invalid-separators": "1__0",
    "invalid-suffix": "10_",
}
INVALID = {
    f"malformed-{i}": v
    for i, v in enumerate(
        [
            b"\x00",
            b"\r",
            b"\n",
            b"\x7f",
            b"\xff",
            "é".encode(),
            b"\x01",
            b"\t",
            b"\x1b[13u",
            b"\x1b\x00",
        ]
    )
}
FRAGMENTS = [f"fragment-{i}" for i in range(2, len(packet(120, wheel())))]
OTHER = "split vsplit no-focus-loss scroll-split large-burst clipped pane-identity partial-owner csi-restore insert-after close-while-scrolled helix-select".split()
QUOTED = {
    "single-quote": "'mouse_scroll_lines'",
    "double-quote": '"mouse_scroll_lines"',
    "escaped-key": r'"mouse\u005fscroll_lines"',
}
ALL = COMMON + list(BAD) + list(INVALID) + FRAGMENTS + OTHER + list(QUOTED) + ["grow-inverted"]


def exercise(exe, vm, name):
    if name in BAD:
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            p = Path(d)
            (p / "bad.toml").write_text("mouse_scroll_lines = " + BAD[name] + "\n")
            res = subprocess.run(
                [exe, "--config", "bad.toml", "--check-config"],
                cwd=d,
                env=environment(p),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(
                res.returncode and b"mouse_scroll_lines" in res.stderr,
                "accepted invalid wheel setting",
            )
        return
    if name in ("split", "vsplit"):
        combined(exe, vm, name)
        return
    opts = {}
    if name in MARGINS:
        opts.update(lines=MARGINS[name][0], margin=MARGINS[name][1])
    if name == "disabled-open":
        opts.update(lines=0)
    if name in ("scroll-split", "pane-identity"):
        opts.update(both=True, dismiss="C-v", width=143)
    if name == "clipped":
        opts.update(width=49, height=10)
    if name in ("grow-zero", "grow-open"):
        opts.update(
            height=12 if name == "grow-zero" else 10,
            count=25 if name == "grow-zero" else 44,
            lines=0,
        )
    if name == "grow-inverted":
        # Rust panics with min > max. Keep K1's safe last-result behavior.
        opts.update(count=8, margin=100, height=10)

    def setup(root, script, args):
        if name in QUOTED:
            config = root / "override.toml"
            config.write_text("wrap=false\n" + QUOTED[name] + " = 0\n")
            args.extend(["--config", config.name])
        if name == "helix-select":
            args.append("--helix")
        if name not in COMMON:
            relay(root, args, vm, "hold" if name == "partial-owner" else name)

    c = case(name, **opts)
    w = c["width"]
    with opened(exe, c, vm, modify=setup) as (root, run):
        reveal(run, c)
        if name.startswith("grow-"):
            key(run, "G")
            time.sleep(0.18)
            height, first, mark, target = {
                "grow-zero": (35, 1, 25, 25),
                "grow-open": (26, 22, 20, 41),
                "grow-inverted": (50, 1, 8, 8),
            }[name]
            key(run, f"resize-120-{height}")
            time.sleep(0.15)
            press(run, w, wheel(name != "grow-inverted"))
            snapshot(root, run, first, mark)
            key(run, "Enter")
            success(run, f"{target}:5")
            close(run)
            return
        if name in QUOTED:
            press(run, w, wheel())
            snapshot(root, run, 1, 1)
            key(run, "Enter")
            success(run, "1:5")
            close(run)
            return
        if name == "waiting-g":
            dismiss(run)
            raw(run, b"Gg")
            wait(run, lambda s: "4:1" in s[-2])
            press(run, w, wheel(repeat=2))
            snapshot(root, run, 1, 1)
            key(run, "g")
            wait(run, lambda s: "1:1" in s[-2])
            key(run, "C-w w")
            time.sleep(0.13)
            close(run)
            return
        if name == "helix-select":
            dismiss(run)
            key(run, "v")
            wait(run, lambda s: "SEL 1/1" in s[-2])
            press(run, w, wheel())
            wait(run, lambda s: "blue.txt:4:5:" in s[1] and "SEL 1/1" in s[-2] and "1:1" in s[-2])
            key(run, "l")
            wait(run, lambda s: "1:2" in s[-2] and "SEL 1/1" in s[-2])
            dismiss(run)
            key(run, "C-w w")
            time.sleep(0.14)
            close(run)
            return
        if name in MODES:
            dismiss(run)
            raw(run, MODES[name])
            time.sleep(0.16)
            before_mode = rows(run)[-2].strip().split()[0]
            press(run, w, wheel())
            time.sleep(0.2)
            s = rows(run)
            if name in ("command-mode", "search-mode"):
                require(
                    "blue.txt:1:5:" in s[1] and MODES[name].decode() in s[-1], "modal wheel leak"
                )
            else:
                require(
                    "blue.txt:4:5:" in s[1] and "1:1" in s[-2] and "[+]" not in s[-2],
                    "lost edit or focus",
                )
                if name == "insert":
                    require("INSERT" in s[-2], "left Insert")
                if name == "visual":
                    # The current K1 Vim subset stays in Normal on v.
                    # In each editor the wheel must preserve the previous mode.
                    require(
                        before_mode == ("NORMAL" if vm else "VISUAL") and before_mode in s[-2],
                        "wheel changed mode",
                    )
            if name == "pending-count":
                key(run, "j")
                wait(run, lambda s: "3:1" in s[-2])
            elif name == "pending-delete":
                key(run, "d")
                wait(run, lambda s: "[+]" in s[-2] and "Cobalt leaf" in s[0])
                key(run, "u")
                wait(run, lambda s: "[+]" not in s[-2])
            else:
                dismiss(run)
            key(run, "C-w w")
            time.sleep(0.12)
            close(run)
            return
        if name in MARGINS:
            _, _, first, mark = MARGINS[name]
            press(run, w, wheel())
            snapshot(root, run, first, mark)
            source(run)
            close(run)
            return
        if name in INVALID:
            raw(run, b"\x1b[<65;62;" + INVALID[name] + b"4M")
            snapshot(root, run, 1, 1)
            source(run)
            press(run, w, wheel())
            snapshot(root, run, 4, 4)
            require(not requests(root), "malformed activation")
            close(run)
            return
        if name in FRAGMENTS:
            n = int(name.split("-")[1])
            sequence = packet(w, wheel())
            raw(run, sequence[:n])
            time.sleep(0.08)
            raw(run, sequence[n:])
            snapshot(root, run, 4, 4)
            source(run)
            close(run)
            return
        if name in ("scroll-split", "pane-identity"):
            press(run, w, wheel(repeat=2))
            time.sleep(0.14)
            require("1:5 [2/2]" in rows(run)[-2], "wheel moved editor")
            if name == "pane-identity":
                press(run, w, pair(2))
            else:
                key(run, "Enter")
            where = "8:5" if name == "pane-identity" else "10:5"
            wait(run, lambda s: where + " [2/2]" in s[-2])
            require(history(root, vm) == [DOT] and not picker_history(root, vm), "history changed")
            close(run)
            return
        if name == "partial-owner":
            press(run, w, pair(3))
            wait(run, lambda s: (root / ".waiting").exists())
            raw(run, b"\x1b[<65;65;")
            time.sleep(0.1)
            (root / ".release").touch()
            success(run, "3:5")
            raw(run, b"3M")
            snapshot(root, run, 1, 3)
            close(run)
            return
        if name == "csi-restore":
            raw(run, b"\x1b[")
            time.sleep(0.08)
            key(run, "resize-111-23")
            time.sleep(0.14)
            raw(run, b"<65;66;5M")
            snapshot(root, run, 1, 1, width=111)
            press(run, 111, wheel())
            snapshot(root, run, 4, 4, width=111)
            close(run)
            return
        if name == "no-focus-loss":
            dismiss(run)
            press(run, w, wheel())
            snapshot(root, run, 4, 4)
            key(run, "j")
            wait(run, lambda s: "2:1" in s[-2])
            press(run, w, click(7))
            key(run, "j")
            snapshot(root, run, 4, 8)
            close(run)
            return
        if name == "insert-after":
            dismiss(run)
            raw(run, b"i")
            wait(run, lambda s: "INSERT" in s[-2])
            press(run, w, wheel())
            time.sleep(0.16)
            raw(run, b"Z")
            wait(run, lambda s: "Zamber kite" in s[0] and "1:2" in s[-2])
            dismiss(run)
            key(run, "u")
            time.sleep(0.1)
            source(run)
            return
        if name == "clipped":
            press(run, w, wheel(column=49, row=7))
            snapshot(root, run, 4, 4, width=w)
            key(run, "Enter")
            success(run, "7:5")
            close(run)
            return
        if name == "large-burst":
            press(run, w, wheel(repeat=85))
            wait(run, lambda s: "blue.txt:24:5:" in s[1])
            snapshot(root, run, 24, 4)
            source(run)
            close(run)
            return
        if name == "close-while-scrolled":
            press(run, w, [wheel(), b"q"])
            wait(run, lambda s: TITLE not in s[0])
            require(not requests(root), "wheel opened on close")
            source(run)
            return
        if name in ("keep-center", "keep-margin", "move-old"):
            row = {"keep-center": 12, "keep-margin": 7, "move-old": 2}[name]
            press(run, w, [click(row), wheel()])
            snapshot(root, run, 4, max(row - 3, 4))
        elif name == "stay-bottom":
            key(run, "G")
            time.sleep(0.12)
            press(run, w, wheel())
            snapshot(root, run, 24, 21)
        elif name == "return":
            press(run, w, [wheel(repeat=12), wheel(False, repeat=12)])
            snapshot(root, run, 1, 18)
        elif name in ("edge", "wheel-release", "header-release"):
            press(
                run,
                w,
                wheel(
                    column=64,
                    row=0 if name == "header-release" else 21,
                    suffix="M" if name == "edge" else "m",
                ),
            )
            snapshot(root, run, 4, 4)
        elif name == "title-up":
            key(run, "G")
            time.sleep(0.14)
            press(run, w, wheel(False, row=0, column=1))
            snapshot(root, run, 21, 18)
        elif name == "keyboard-click":
            press(run, w, [wheel(), click(8), b"\r"])
            wait(run, lambda s: "blue.txt" in s[-2] and "11:5" in s[-2])
        elif name == "disabled-open":
            press(run, w, [click(7), wheel(), click(7)])
            wait(run, lambda s: "blue.txt" in s[-2] and "7:5" in s[-2])
        elif name == "scroll-round-trip":
            press(run, w, [click(8), wheel(), wheel(False), click(8)])
            wait(run, lambda s: "blue.txt" in s[-2] and "8:5" in s[-2])
        else:
            raise ValueError(name)
        close(run)
        require(not history(root, vm) and not picker_history(root, vm), "history changed")


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    require(len(ALL) == len(set(ALL)), "duplicate test")
    results = {}
    for p in PROFILES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results["rust-" + p] = list(pool.map(lambda n: check(red(p), None, n), COMMON))
        print(p, len(COMMON), "Rust controls passed", flush=True)
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "review checks passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
