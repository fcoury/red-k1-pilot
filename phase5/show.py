"""Inspect a visible key journey. Print only after every observed state matches Red."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cases import public
from check import executable
from freeze import oracle
from harness import compare, replay


def shown(key):
    return {"\x1b": "Esc", "\x12": "Ctrl-R", "\x08": "BS", "\r": "Enter", " ": "Space"}.get(
        key, key
    )


def run(name):
    scenarios = {c[0]: c for c in public()}
    if name not in scenarios:
        raise SystemExit("Unknown case. Use --list for available journeys.")
    case = scenarios[name]
    program = executable("release")
    if not program.exists():
        raise SystemExit("Build the pilot first with phase5/check.py")
    reference = replay(oracle("release"), [case], True)
    candidate = replay(program, [case])
    compare(reference, candidate)
    print(f"{name} matched Red after each key. Cursor is (grapheme, line).")
    print("Key     Mode     Cursor  History   Text and registers")
    for key, (s, _) in zip(["Start", *case[-1]], candidate[0][1], strict=True):
        mode = s["mode"] + ("…" if s["pending"] else "")
        cursor = ",".join(map(str, s["cursor"]))
        hist = f"{s['current']}/{s['nodes']}" + ("*" if s["active"] else "")
        detail = repr(s["text"])
        for reg, slot in (("register", '"'), ("a", "a")):
            if s[reg] is not None:
                shape, items = s[reg]
                kind = {1: "char", 2: "line", 3: "range", 4: "block"}[shape]
                detail += f"  {slot}={items[0]!r} ({kind})"
        if s["ranges"]:
            detail += f"  selection={s['ranges'][0]}"
        if s["error"]:
            detail += f"  {s['error']}"
        print(f"{shown(key):7} {mode:8} {cursor:7} {hist:9} {detail}")
    print(
        "History shows current node / total nodes. * means an open edit. … means more keys expected."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?", default="vim-journey")
    parser.add_argument("--list", action="store_true")
    options = parser.parse_args()
    if options.list:
        for name, _, _, keys in public():
            print(name, " ".join(map(shown, keys)))
    else:
        run(options.case)
