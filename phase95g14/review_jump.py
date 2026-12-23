"""Keep the independent mode and partial-report findings reproducible."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_jump import fixed, verify, WORK, host, require
from reference_jump import PROFILES, opened, red, mouse, send, keys, rows, wait, ready
from cases_jump import aim
from live_jump import sent, at

CASES = [
    "visual",
    "visual-line",
    "insert",
    "insert-icon",
    "insert-file",
    "insert-type",
    "insert-module",
    "count",
    "delete",
    "prefix",
    "repeated",
    "fragment-before",
    "fragment-during",
    "fragment-short",
]


def fragmented(run, kind):
    partial = "\x1b[<0;32;1"
    if kind == "fragment-before":
        sent(run, partial)
        time.sleep(0.15)
    width, height = ("35", "24") if kind != "fragment-short" else ("80", "9")
    run("resize-window", "-t", "pilot", "-x", width, "-y", height)
    wait(run, lambda s: "Resize" in str(s))
    if kind != "fragment-before":
        sent(run, partial)
        time.sleep(0.15)
    run("resize-window", "-t", "pilot", "-x", "80", "-y", "24")
    wait(run, lambda s: s[0].endswith(" draw"))
    sent(run, "M")
    at(run, "4:13")
    mouse(run, 32)
    wait(run, lambda s: s[-2].endswith(" 2:12"))


def check(exe, vm, kind):
    c = aim(kind)
    with opened(exe, c, vm) as (root, run):
        ready(root, run, c)
        wait(run, lambda s: s[0].endswith(" draw") and s[-2].endswith(" 4:13"))
        if kind.startswith("fragment-"):
            fragmented(run, kind)
        elif kind == "repeated":
            for x, pos, label in [
                (40, "3:12", "draw"),
                (40, "3:12", "draw"),
                (32, "2:12", "Box"),
                (32, "2:12", "Box"),
                (40, "2:12", "Box"),
                (22, "1:5", "paint"),
                (32, "1:5", "paint"),
            ]:
                mouse(run, x)
                time.sleep(0.12)
                wait(run, lambda s: s[0].endswith(" " + label) and s[-2].endswith(" " + pos))
        elif kind.startswith("visual"):
            line = kind == "visual-line"
            send(run, "V" if line else "v")
            time.sleep(0.2)
            before = "NORMAL" if vm else "V-LINE" if line else "VISUAL"
            wait(run, lambda s: before in s[-2])
            mouse(run, 1 if line else 32)
            time.sleep(0.18)
            pos = "4:13" if line else "2:12"
            wait(run, lambda s: "NORMAL" in s[-2] and s[-2].endswith(" " + pos))
        elif kind.startswith("insert"):
            send(run, "i")
            wait(run, lambda s: "INSERT" in s[-2])
            x, pos = {
                "insert-icon": (38, "3:12"),
                "insert-file": (1, "4:13"),
                "insert-module": (22, "1:5"),
            }.get(kind, (32, "2:12"))
            mouse(run, x)
            time.sleep(0.15)
            wait(run, lambda s: "INSERT" in s[-2] and s[-2].endswith(" " + pos))
            if kind == "insert-type":
                send(run, "Z")
                wait(run, lambda s: "struct ZBox" in str(s))
                pos = "2:13"
            keys(run, ["Escape"])
            wait(run, lambda s: "NORMAL" in s[-2] and s[-2].endswith(" " + pos))
            if kind == "insert-type":
                send(run, "u")
                wait(
                    run,
                    lambda s: "struct Box" in str(s)
                    and "[+]" not in s[-2]
                    and s[-2].endswith(" 4:13"),
                )
        else:
            key = {"count": "2", "delete": "d", "prefix": "g"}[kind]
            send(run, key)
            time.sleep(0.17)
            mouse(run, 32)
            at(run, "4:13" if kind == "prefix" else "2:12", 0.3)
            if kind == "count":
                require("2" not in rows(run)[-1], "count retained")
            if kind == "delete":
                require("d" in rows(run)[-1], "operator lost")
            keys(run, ["Escape"])
        return kind


def execute(exe, vm):
    # Only K1 has the 48 by 10 resize prompt.
    selected = CASES if vm else [name for name in CASES if not name.startswith("fragment-")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda n: check(exe, vm, n), selected))


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    results = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        results[mode] = execute(exe, vm)
        print(mode, len(results[mode]), "review outcomes passed", flush=True)
    verify(receipt)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
