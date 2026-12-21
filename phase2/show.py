"""Print a small side-by-side-checked text example from the staged K1 component."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK
from harness import compare, replay


def show(text, width, tab, mode):
    if len(text.encode()) > 256 or not 0 <= width <= 120 or not 0 <= tab <= 120:
        raise SystemExit("Use up to 256 UTF-8 bytes and widths from 0 to 120.")
    n = len(text.encode()) + 1
    cases = [
        ("bytes", 1, text, list(range(n))),
        ("display", 3, text, [tab, 0, *range(n)]),
        ("layout", 4, text, [mode, width, tab]),
    ]
    binary = WORK / "release/text"
    if not binary.exists():
        raise SystemExit("Build the reference and run phase2/check.py first.")
    expected, _ = replay(WORK / "release/oracle", cases)
    observed, _ = replay(binary, cases)
    compare(expected, observed)
    raw, columns, layout = (values for _, _, values in observed)
    print("K1 matched Red for", repr(text))
    print(" grapheme   byte   scalar   UTF-16   cell   caret (row, cell)")
    rows = []
    at = 1
    for _ in range(layout[0]):
        start, end, br, count = layout[at : at + 4]
        at += 4
        rows.append(
            (start, end, ("end", "soft", "hard")[br], bytes(layout[at : at + count]).decode())
        )
        at += count
    points = layout[at]
    at += 1
    # Walk actual boundaries so the navigation output also handles ASCII CRLF.
    byte = 0
    for g in range(points):
        scalar = raw[byte * 3 + 1]
        utf16 = len(text[:scalar].encode("utf-16-le")) // 2
        if raw[utf16 * 3 + 2] != byte:
            raise ValueError("UTF-16 inversion failed")
        col = columns[g * 13 + 7] | (columns[g * 13 + 11] << 32)
        row, x = layout[at + g * 2 : at + g * 2 + 2]
        print(f"{g:9} {byte:6} {scalar:8} {utf16:8} {col:6}   ({row}, {x})")
        byte = columns[byte * 13 + 5]
    for i, (start, end, br, value) in enumerate(rows):
        print(f"row {i:>2}   source {start}..{end}   {br:4}   {value!r}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("text", nargs="?", default="a👋e\u0301\t漢 fox")
    cli.add_argument("--width", type=int, default=6)
    cli.add_argument("--tab", type=int, default=4)
    cli.add_argument(
        "--grapheme", action="store_true", help="wrap at grapheme boundaries instead of words"
    )
    args = cli.parse_args()
    show(args.text, args.width, args.tab, 0 if args.grapheme else 1)
