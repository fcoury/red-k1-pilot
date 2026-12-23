"""Review controls for click identity, short reports, modal isolation and bar coexistence."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_click import WORK, host, verify, fixed, require
from reference_click import (
    case,
    click,
    pair,
    tap,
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
)
from reference_panel import PLUGIN
from live_activate import source, success, requests, relay, dismiss, close
from live_click import selected
import reference_press as bars
from live_press import setup as split_setup, jump as bar_jump


def combined(exe, vm, axis):
    c = bars.press("coexist", axis, width=179)

    def install(root, args):
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        (root / "shade.txt").write_text("shadelit09\nelse shadelit09\n")
        (root / ".ignore").write_text("red/\n*.lua\n")
        args[2:2] = [
            "--plugin",
            "project_search.lua",
            "--grant-project-search",
            GRANT,
            "--grant-project-panel",
            GRANT,
        ]

    with bars.opened(exe, c, vm, modify=install) as (root, run):
        split_setup(root, run, c)
        p = case("mixed", width=179, query="shadelit09")
        reveal(run, p)
        press(run, 179, click(2))
        time.sleep(0.15)
        require("6:10 [1/2]" in rows(run)[-2], "mouse escaped to split")
        dismiss(run)
        time.sleep(0.22)
        xy = bars.point(rows(run), c)
        bar_jump(run, xy)
        require(TITLE in rows(run)[0], "bar click closed panel")
        press(run, 179, click(1))
        time.sleep(0.12)
        close(run)
        require("2:12 [2/2]" in rows(run)[-2], "panel click moved editor")


COMMON = "different-column two-rows header-then-row empty-then-row keyboard scroll-index same-row slow light-press refocus-title refocus-blank refocus-row reset third-row top-left bottom-right".split()
FRAGMENTS = [f"fragment-{i}" for i in range(2, len(tap(120, click(3, release=False))))]
CONTROL = "insert command-line search operator split vsplit small-inactive resize partial-delay partial-activation partial-modal rapid-escape rapid-control ctrl-w-hidden same-split hidden cycle re-export".split()
BAD_BYTES = {
    "nul": b"\x00",
    "ctrl-a": b"\x01",
    "del": b"\x7f",
    "high": b"\xff",
    "utf8": "é".encode(),
    "tab": b"\t",
    "cr": b"\r",
    "lf": b"\n",
    "ctrl-k": b"\x0b",
    "csi-enter": b"\x1b[13u",
    "escape-cr": b"\x1b\r",
    "escape-nul": b"\x1b\x00",
}
MALFORMED = {
    f"{mode}-{name}": (mode, value)
    for mode in ("insert", "focused")
    for name, value in BAD_BYTES.items()
}
COMMON += list(MALFORMED) + ["nested-press", "nested-column", "drained-final"]
CONTROL += [
    "cancel-fragment",
    "escape-fragment",
    "recover-report",
    "recover-text",
    "track-lifetime",
]
CONTROL += ["nested-paste", "ordinary-paste", "nested-timeout", "valid-after-invalid"]
ALL = COMMON + FRAGMENTS + CONTROL


def exercise(exe, vm, name):
    if name in ("split", "vsplit"):
        combined(exe, vm, name)
        return
    c = case(
        name,
        count=44 if name in ("bottom-right", "scroll-index") else 6,
        light=name == "light-press",
        width=60 if name in ("small-inactive", "ctrl-w-hidden") else 120,
    )
    if name == "same-split":
        c.update(both=True, dismiss="C-v")

    def setup(root, script, args):
        if name not in COMMON:
            relay(
                root, args, vm, "hold" if name in ("partial-activation", "nested-timeout") else name
            )

    with opened(exe, c, vm, modify=setup) as (root, run):
        if name == "track-lifetime":
            require(
                run(
                    "display-message",
                    "-p",
                    "-t",
                    "pilot",
                    "#{mouse_standard_flag} #{mouse_sgr_flag}",
                ).strip()
                == "0 0",
                "early capture",
            )
        reveal(run, c)
        if name == "track-lifetime":

            def tracking(value):
                wait(
                    run,
                    lambda s: run(
                        "display-message",
                        "-p",
                        "-t",
                        "pilot",
                        "#{mouse_standard_flag} #{mouse_sgr_flag}",
                    ).strip()
                    == value,
                )

            tracking("1 1")
            dismiss(run)
            tracking("1 1")
            key(run, "resize-52-15")
            tracking("0 0")
            key(run, "resize-120-24")
            tracking("1 1")
            key(run, "C-w w")
            time.sleep(0.11)
            close(run)
            tracking("0 0")
            return
        prefix = b"\x1b[<0;80;"
        if name == "nested-timeout":
            press(run, 120, pair(2))
            wait(run, lambda s: (root / ".waiting").exists())
            raw(run, prefix + b"\x1b[200~DRAFT")
            wait(run, lambda s: TITLE not in s[0])
            (root / ".release").touch()
            raw(run, b"\x1b[201~")
            time.sleep(0.16)
            source(run)
            return
        if name in ("nested-paste", "ordinary-paste"):
            dismiss(run)
            raw(run, b"i")
            wait(run, lambda s: "INSERT" in s[-2])
            start = prefix if name == "nested-paste" else tap(120, click(3))
            raw(run, start + b"\x1b[200~DRAFT\x1b[201~Z")
            text = "Zamber kite" if name == "nested-paste" else "DRAFTZamber kite"
            wait(run, lambda s: text in s[0])
            require(("DRAFT" in rows(run)[0]) == (name == "ordinary-paste"), "wrong paste")
            dismiss(run)
            key(run, "u")
            time.sleep(0.14)
            source(run)
            return
        if name == "valid-after-invalid":
            raw(run, prefix + b"\x004M" + tap(120, click(3)) * 2)
            success(run, "3:5")
            close(run)
            return
        if name in ("nested-press", "nested-column", "drained-final"):
            if name == "drained-final":
                raw(run, prefix + b"\xff4M" + tap(120, click(3)))
                selected(root, run, 3)
            else:
                first = 3 if name == "nested-press" else 2
                press(run, 120, [click(first), prefix, click(3)])
                selected(root, run, first)
            source(run)
            close(run)
            return
        if name in MALFORMED:
            mode, byte = MALFORMED[name]
            if mode == "insert":
                dismiss(run)
                raw(run, b"i")
                wait(run, lambda s: "INSERT" in s[-2])
            raw(run, prefix + byte + b"4M")
            time.sleep(0.22)
            if mode == "insert":
                s = rows(run)
                require(
                    "INSERT" in s[-2]
                    and "[+]" not in s[-2]
                    and "1:1" in s[-2]
                    and "amber kite" in s[0],
                    "mouse bytes edited text",
                )
                dismiss(run)
                key(run, "C-w w")
                time.sleep(0.13)
            else:
                source(run)
                selected(root, run, 1)
            close(run)
            return
        if name in ("cancel-fragment", "escape-fragment"):
            press(
                run, 120, [*pair(3), prefix + (b"\x03" if name == "cancel-fragment" else b"\x1b")]
            )
            time.sleep(0.28)
            source(run)
            dismiss(run)
            return
        if name == "recover-text":
            dismiss(run)
            raw(run, b"i" + prefix + b"\x004MZ")
            wait(run, lambda s: "Zamber kite" in s[0])
            require("1:2" in rows(run)[-2], "lost or injected text")
            dismiss(run)
            key(run, "u")
            time.sleep(0.12)
            source(run)
            return
        if name == "recover-report":
            raw(run, prefix + tap(120, click(3)) + tap(120, click(4)))
            selected(root, run, 4)
            source(run)
            close(run)
            return
        if name in COMMON:
            expected = 3
            pos = None
            if name.startswith("refocus"):
                dismiss(run)
            if name == "slow":
                press(run, 120, click(3))
                time.sleep(0.56)
                events = click(3)
            elif name == "keyboard":
                events = [click(3), b"\r"]
                pos = 3
            elif name == "scroll-index":
                events = [click(3), b"\x06", click(3)]
            elif name == "different-column":
                events = pair(3, 1, 64)
                pos = 3
            elif name == "top-left":
                events = pair(1, 1)
                expected = pos = 1
            elif name == "bottom-right":
                events = pair(21, 64)
                expected = pos = 21
            elif name == "same-row":
                events = [click(3), b"k", click(3)]
                pos = 3
            elif name == "reset":
                events = [click(3), click(2), click(3)]
            elif name == "third-row":
                events = [click(5), *pair(3)]
                pos = 3
            else:
                events = {
                    "two-rows": [click(2), click(3)],
                    "empty-then-row": [click(3), click(9), click(3)],
                    "header-then-row": [click(3), click(0), click(3)],
                    "refocus-title": [click(0), b"jj"],
                    "refocus-blank": [click(8), b"jj"],
                    "refocus-row": [click(2), b"j"],
                    "light-press": click(3),
                }[name]
            press(run, 120, events)
            time.sleep(0.3)
            v = observe(root, run, 120, c["light"])
            require(
                v["selected"] == expected
                and v["file"] == ("blue.txt" if pos else "ink.txt")
                and v["position"] == (f"{pos}:5" if pos else "1:1"),
                "wrong selection, focus or jump",
            )
            close(run)
            require(not history(root, vm) and not picker_history(root, vm), "history changed")
            return
        if name in FRAGMENTS:
            packet = tap(120, click(3, release=False))
            cut = int(name.split("-")[1])
            raw(run, packet[:cut])
            time.sleep(0.10)
            raw(run, packet[cut:] + packet)
            success(run, "3:5")
            close(run)
            return
        if name in ("rapid-escape", "rapid-control"):
            press(run, 120, [*pair(2), b"\x1b" if name == "rapid-escape" else b"\x03"])
            time.sleep(0.28)
            source(run)
            require(not (root / ".state").exists(), "history escaped")
            dismiss(run)
            return
        if name in ("partial-delay", "resize"):
            raw(run, b"\x1b[" if name == "partial-delay" else b"\x1b[<0;")
            time.sleep(0.13)
            key(run, "resize-111-23")
            time.sleep(0.14)
            raw(run, (b"<0;" if name == "partial-delay" else b"") + b"61;4M")
            selected(root, run, 1, 111)
            press(run, 111, pair(3))
            success(run, "3:5")
            close(run)
            return
        if name == "partial-activation":
            press(run, 120, pair(2))
            wait(run, lambda s: (root / ".waiting").exists())
            raw(run, b"\x1b[<0;65;")
            time.sleep(0.1)
            (root / ".release").touch()
            success(run)
            raw(run, b"4M")
            selected(root, run, 2)
            close(run)
            return
        if name == "same-split":
            press(run, 120, pair(5))
            wait(run, lambda s: "5:5 [2/2]" in s[-2])
            close(run)
            return
        if name == "cycle":
            press(run, 120, click(2))
            time.sleep(0.12)
            close(run)
            reveal(run, c)
            press(run, 120, click(2))
            selected(root, run, 2)
            source(run)
            close(run)
            return
        dismiss(run)
        if name in ("small-inactive", "ctrl-w-hidden"):
            press(run, 60, pair(3))
            time.sleep(0.17)
            require(TITLE not in rows(run)[0] and not requests(root), "hidden hit")
            key(run, "C-w w")
            wait(run, lambda s: TITLE in s[0])
            press(run, 60, pair(2))
            success(run)
            close(run)
            return
        if name in ("partial-modal", "re-export"):
            begin(run, c)
            export(run)
            if name == "partial-modal":
                raw(run, b"\x1b[<0;61;")
                time.sleep(0.09)
                raw(run, b"4M")
            dismiss(run)
            press(run, 120, click(3))
            selected(root, run, 3)
            source(run)
            close(run)
            return
        if name == "hidden":
            key(run, "resize-58-17")
            wait(run, lambda s: TITLE not in s[0])
            press(run, 58, pair(3))
            time.sleep(0.14)
            key(run, "resize-120-24")
            wait(run, lambda s: TITLE in s[0])
            press(run, 120, click(3))
            selected(root, run, 3)
            source(run)
            close(run)
            return
        stroke = {"insert": b"i", "command-line": b":", "search": b"/", "operator": b"d"}[name]
        raw(run, stroke)
        time.sleep(0.14)
        press(run, 120, pair(3))
        time.sleep(0.2)
        require(not requests(root), "click escaped editing")
        dismiss(run)
        key(run, "C-w w")
        time.sleep(0.12)
        selected(root, run, 1)
        close(run)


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
