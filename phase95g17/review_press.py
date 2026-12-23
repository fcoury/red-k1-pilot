"""Compare focused mode, visible caret, inserted text and undo around real pane presses."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_press import WORK, host, verify, fixed, require
from live_press import (
    press,
    setup,
    opened,
    send,
    wait,
    position,
    mouse,
    keys,
    focus,
    rows,
    at,
    raw,
    requests,
)
from reference_press import red, PROFILES

CASES = [
    "insert",
    "insert-shared",
    "insert-type",
    "type-shared",
    "insert-file",
    "count",
    "prefix",
    "visual",
    "visual-line",
    "repeat",
    "repeat-shared",
    "shared-filename",
    "shift",
    "alt",
    "method",
    "focus-only",
    "undo-transfer",
    "undo-repeat",
    "undo-after-file",
    "indent-shared",
    "count-shared-file",
    "count-shared",
    "end-transfer",
    "end-shared",
    "forward-transfer",
    "forward-shared",
    "label-transfer",
    "label-shared",
    "return-transfer",
    "return-shared",
]
EXTRA = ["burst", "burst-shared", "pending-delete", "edited-first"]


def insertion(run, name, xy):
    if name.startswith(("forward-", "label-")):
        forward = name.startswith("forward-")
        send(run, "gg0i" if forward else "i")
        wait(run, lambda s: "INSERT" in s[-2])
        time.sleep(0.18)
        mouse(run, xy[0] if forward else 11, 12)
        wait(run, lambda s: position(s, "2:12" if forward else "4:13", 2))
        send(run, "<Esc>" if forward else "Y<Esc>")
        frame = wait(run, lambda s: "NORMAL" in s[-2])
        require(position(frame, "2:11" if forward else "4:14", 2), "lost original Insert entry")
        if not forward:
            require("Ywork();" in frame[15], "filename changed the insertion point")
            send(run, "u")
            at(run, "6:10" if name.endswith("-shared") else "4:13", 2)
    elif name.startswith(("end-", "return-")):
        send(run, "A")
        wait(run, lambda s: position(s, "6:21", 1) and "INSERT" in s[-2])
        time.sleep(0.18)
        mouse(run, *xy)
        wait(run, lambda s: position(s, "2:12", 2) and "INSERT" in s[-2])
        if name.startswith("return-"):
            time.sleep(0.18)
            mouse(run, 11, 1)
            wait(run, lambda s: position(s, "6:21", 1) and "INSERT" in s[-2])
            send(run, "Z<Esc>")
            frame = wait(run, lambda s: "NORMAL" in s[-2] and "[+]" in s[-2])
            require("fn size() {}Z" in frame[6], "typed before end of line")
            if name == "return-shared":
                require("fn size() {}Z" in frame[17], "sibling lost inserted text")
            return
        keys(run, ["Escape"])
        wait(run, lambda s: "NORMAL" in s[-2])
        focus(run)
        wait(run, lambda s: position(s, "6:20", 1) and "size" in s[0])
    elif name.startswith("undo-"):
        send(run, "i")
        wait(run, lambda s: "INSERT" in s[-2])
        if name == "undo-after-file":
            mouse(run, 11, 12)
            wait(run, lambda s: position(s, "4:13", 2))
            time.sleep(0.18)
        mouse(run, *xy)
        wait(run, lambda s: position(s, "2:12", 2) and s[11].endswith(" Pen"))
        repeat = name == "undo-repeat"
        if repeat:
            mouse(run, 22, 12)
            wait(run, lambda s: position(s, "1:5", 2))
        label, row, column = ("scale", 1, 5) if repeat else ("Pen", 2, 12)
        send(run, "ZZ<Esc>")
        wait(run, lambda s: "ZZ" + label in s[11 + row] and "NORMAL" in s[-2])
        for count in (1, 0):
            send(run, "u")
            frame = wait(run, lambda s: position(s, f"{row}:{column + count}", 2))
            require(" " + "Z" * count + label in frame[11 + row], "wrong Insert undo group")
            require(("[+]" in frame[-2]) == bool(count), "wrong undo checkpoint")
    else:
        before = rows(run)[15]
        file = name != "count-shared"
        if name == "indent-shared":
            keys(run, ["A", "Enter"])
            wait(run, lambda s: position(s, "7:9", 1))
        else:
            send(run, "3iW" if file else "3i")
            wait(run, lambda s: "INSERT" in s[-2] and (not file or "fWn" in s[6]))
        time.sleep(0.2)
        mouse(run, 11 if file else xy[0], 12)
        wait(run, lambda s: position(s, "4:13" if file else "2:12", 2))
        send(run, "<Esc>" if file else "Y<Esc>")
        frame = wait(run, lambda s: "NORMAL" in s[-2])
        require(frame[15] == before and "work();" in before, "cleanup modified the target line")
        require(position(frame, "4:13" if file else "2:13", 2), "wrong Escape cursor")
        if not file:
            require(" YBox" in frame[13], "count survived the press")
        send(run, "u")
        wait(run, lambda s: position(s, "6:10", 2) and "[+]" not in s[-2])


def check(exe, vm, name):
    c = press(name, "split", same="shared" in name)
    with opened(exe, c, vm) as (root, run):
        xy = setup(root, run, c)
        size = len(requests(root))
        if name.startswith(
            ("end-", "undo-", "count-shared", "indent-", "forward-", "label-", "return-")
        ):
            insertion(run, name, xy)
        elif name.startswith("burst"):
            raw(run, "i\x1b[<0;32;12M\x1b[<0;32;12mZ\x1b")
            wait(run, lambda s: "NORMAL" in s[-2] and "[+]" in s[-2] and "[2/2]" in s[-2])
            time.sleep(0.36)
            screen = rows(run)
            if "Zwork" in screen[15]:
                require(" 4:" in screen[-2], "a delayed action moved the cursor after typing")
            else:
                require(
                    ("ZBox" if c["same"] else "ZPen") in screen[13] and position(screen, "2:13", 2),
                    "misdirected edit",
                )
            if not c["same"]:
                require("Z" not in str(screen[:10]), "wrong document edited")
        elif name.startswith("repeat"):
            for x, y, line, which in [
                (40, 12, "3:12", 2),
                (32, 12, "2:12", 2),
                (32, 1, "2:12", 1),
                (22, 12, "1:5", 2),
                (22, 1, "1:5", 1),
                (32, 12, "1:5", 2),
            ]:
                mouse(run, x, y)
                time.sleep(0.17)
                wait(run, lambda s: position(s, line, which))
            require(size == len(requests(root)), "repeat caused a new outline lookup")
        elif name in ("count", "prefix", "pending-delete", "visual", "visual-line"):
            send(
                run,
                {
                    "count": "2",
                    "prefix": "g",
                    "pending-delete": "d",
                    "visual": "v",
                    "visual-line": "V",
                }[name],
            )
            time.sleep(0.14)
            if name.startswith("visual"):
                mode = "NORMAL" if vm else "VISUAL" if name == "visual" else "V-LINE"
                wait(run, lambda s: mode in s[-2])
            mouse(run, *xy)
            if name in ("prefix", "pending-delete"):
                at(run, "6:10", 1, 0.28)
            else:
                wait(run, lambda s: position(s, "2:12", 2) and "NORMAL" in s[-2])
                if name == "count":
                    require("2" not in rows(run)[-1], "count survived")
            keys(run, ["Escape"])
        elif name in ("shift", "alt", "method", "focus-only", "shared-filename"):
            x = {"method": 40, "focus-only": 77, "shared-filename": 11}.get(name, 32)
            mouse(run, x, 12, {"shift": 4, "alt": 8}.get(name, 0))
            pos = "3:12" if x == 40 else "2:12" if x == 32 else "4:13"
            wait(run, lambda s: position(s, pos, 2))
            focus(run)
            wait(run, lambda s: position(s, "6:10", 1))
        else:
            send(run, "iX" if name == "edited-first" else "i")
            wait(run, lambda s: "INSERT" in s[-2])
            if name == "edited-first":
                wait(run, lambda s: "X" in s[6])
                time.sleep(0.21)
            file = name == "insert-file"
            mouse(run, 1 if file else xy[0], 12)
            where = "4:13" if file else "2:12"
            wait(run, lambda s: "INSERT" in s[-2] and position(s, where, 2))
            typed = name in ("insert-type", "type-shared", "edited-first")
            if typed:
                send(run, "Z")
                wait(run, lambda s: ("ZBox" if c["same"] else "ZPen") in s[13])
                if not c["same"]:
                    require("Z" not in str(rows(run)[:10]), "edited source pane")
                where = "2:13"
            keys(run, ["Escape"])
            wait(run, lambda s: "NORMAL" in s[-2] and position(s, where, 2))
            if typed:
                send(run, "u")
                wait(run, lambda s: "Z" not in s[13] and "[+]" not in s[-2])
                at(run, "6:10" if c["same"] else "2:12", 2)
            focus(run)
            wait(run, lambda s: "[1/2]" in s[-2])
            if name == "edited-first":
                require("X" in rows(run)[6] and "[+]" in rows(run)[-2], "lost source transaction")
                send(run, "u")
                wait(run, lambda s: "X" not in s[6] and "[+]" not in s[-2])
            else:
                at(run, "6:10", 1)
        return name


def exercise(exe, vm):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda n: check(exe, vm, n), CASES + (EXTRA if vm else [])))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    outcomes = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        outcomes[mode] = exercise(exe, vm)
        print(mode, len(outcomes[mode]), "review cases passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(outcomes, indent=2) + "\n")
