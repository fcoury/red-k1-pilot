"""Replay an in-memory K1 edit and compare every step with the pinned Red buffer."""

from pathlib import Path
import argparse
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases import reset, edit, op
from check import executable
from freeze import oracle
from harness import compare, replay


def show(text, start, end, insert):
    original = text[start:end]
    steps = [
        reset(text),
        op(4, 0),
        edit(start, end, insert),
        op(7, 0, 1000000),
        op(5, 0),
        edit(start, start + len(insert), original),
        op(6, 0),
        op(3),
    ]
    labels = [
        "Open",
        "Snapshot 0",
        "Replace",
        "End of line 0",
        "Read snapshot 0",
        "Restore text",
        "Drop snapshot 0",
        "Mark saved",
    ]
    rust = oracle("release")
    k1 = executable("release")
    if not k1.exists() or not rust.exists():
        raise SystemExit("Run phase3/build.py and phase3/check.py first.")
    observed, _ = replay(k1, steps)
    compare(replay(rust, steps)[0], observed)
    print("K1 matched Red at every step.")
    print("Operation           Revision  Dirty  Lines  Live text")
    for step, (meta, live, saved), label in zip(steps, observed, labels, strict=True):
        revision = meta[1] + (meta[2] << 32)
        print(
            f"{label:<18} {revision:>8}    {'yes' if meta[3] else 'no ':3} {meta[7]:>6}  {live.decode()!r}"
        )
        if step[0] == 5:
            print(f"  Snapshot at revision {meta[8]+(meta[9]<<32)} contains {saved.decode()!r}")
        if step[0] == 7:
            print(
                f"  Scalar {meta[8]}, byte {meta[9]}, LSP line {meta[10]}, UTF-16 column {meta[11]}"
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--text", default="a👋\r\n漢")
    p.add_argument("--start", type=int, default=1, help="inclusive Unicode scalar offset")
    p.add_argument("--end", type=int, default=2, help="exclusive Unicode scalar offset")
    p.add_argument("--insert", default="e\u0301")
    args = p.parse_args()
    if not 0 <= args.start <= args.end <= len(args.text):
        p.error("range must be inside the input")
    if len(args.text.encode()) + len(args.insert.encode()) > 4096:
        p.error("use a small example of at most 4096 bytes")
    show(args.text, args.start, args.end, args.insert)
