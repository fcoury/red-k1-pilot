"""Compare a fixture with Red, or try a custom key sequence in standalone K1."""

import argparse
from itertools import chain
import re
from pathlib import Path
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cases import public
from check import executable
from freeze import oracle
from harness import compare, replay
from regressions import review


def shown(key):
    names = {"\x1b": "Esc", "\x12": "Ctrl-R", "\x08": "BS", "\r": "Enter", " ": "Space"}
    if key in names:
        return names[key]
    if len(key) == 1 and (not key.isprintable() or unicodedata.combining(key)):
        return f"U+{ord(key):04X}"
    return key


def key_column(key):
    label = shown(key)
    cells = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in label)
    return label + " " * (7 - cells)


def keystrokes(source):
    codes = {"<esc>": "\x1b", "<enter>": "\r", "<bs>": "\x08", "<c-r>": "\x12", "<lt>": "<"}
    keys = re.sub(r"<(?:esc|enter|bs|c-r|lt)>", lambda m: codes[m[0].lower()], source, flags=re.I)
    if len(keys) > 128 or any(
        (ord(ch) < 32 or 127 <= ord(ch) <= 159) and ch not in codes.values() for ch in keys
    ):
        raise SystemExit("Use up to 128 text keys or <Esc>, <Enter>, <BS> and <C-r>.")
    return keys


def run(options):
    custom = options.keys is not None
    if custom:
        text = options.text if options.text is not None else "one two three\n"
        if len(text.encode()) > 4096:
            raise SystemExit("Use at most 4096 UTF-8 bytes in the example document.")
        case = ("custom", int(options.helix), text, keystrokes(options.keys))
    else:
        scenarios = {c[0]: c for c in chain(public(), review())}
        name = options.case or "vim-journey"
        if name not in scenarios:
            raise SystemExit("Unknown case. Use --list for available journeys.")
        case = scenarios[name]
    program = executable("release")
    if not program.exists():
        raise SystemExit("Build the pilot first with phase5/check.py")
    candidate = replay(program, [case])
    if custom:
        print("Standalone K1 trial. Custom keys are outside the verified fixtures.")
    else:
        reference = replay(oracle("release"), [case], True)
        compare(reference, candidate)
        print(f"{case[0]} matched Red after each key.")
    print("Cursor is (grapheme, line).")
    print("Key     Mode     Cursor  History  Rev  Dirty  Text and registers")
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
        dirty = "yes" if s["dirty"] else "no"
        print(
            f"{key_column(key)} {mode:8} {cursor:7} {hist:8} {s['revision']:<4} {dirty:6} {detail}"
        )
    print(
        "History shows current node / total nodes. * means an open edit. … means more keys expected."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", nargs="?")
    parser.add_argument("--keys", help="K1 only. Example: 'iHi<Esc>0xu<C-r>'")
    parser.add_argument("--text", help="initial document for --keys")
    parser.add_argument("--helix", action="store_true", help="use Helix for --keys")
    parser.add_argument("--list", action="store_true")
    options = parser.parse_args()
    if (options.helix or options.text is not None) and options.keys is None:
        parser.error("--text and --helix require --keys")
    if sum([options.list, options.case is not None, options.keys is not None]) > 1:
        parser.error("choose a named case, --list or --keys")
    if options.list:
        for name, _, _, keys in chain(public(), review()):
            print(name, " ".join(map(shown, keys)))
    else:
        run(options)
