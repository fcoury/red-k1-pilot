"""Display a local history only after K1 agrees with Red on every step."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, oracle
from cases import op, reset, begin, edit, commit, mark, change
from check import executable
from harness import compare, replay

sys.path.insert(0, str(ROOT / "phase1"))
from transport import Peer


def branches():
    return [
        ("Open", reset("cat")),
        ("Set mark", mark(0, 3)),
        ("Begin", begin(1, 3)),
        ("Insert 's'", edit(3, 3, "s")),
        ("Insert '!'", edit(4, 4, "!")),
        ("Commit", commit(5)),
        ("Save", op(8)),
        ("Undo", op(4)),
        ("Begin branch", begin(2, 0)),
        ("Replace", edit(0, 3, "dog")),
        ("Commit", commit(3)),
        ("Undo", op(4)),
        ("Previous child", op(6)),
        ("Redo first", op(5)),
        ("Undo", op(4)),
        ("Next child", op(7)),
        ("Redo second", op(5)),
        ("Begin", begin(3, 3)),
        ("Append", edit(3, 3, "s")),
        ("Move cursor", op(13, 4)),
        ("Checkpoint", op(11)),
        ("Keep typing", edit(4, 4, "?")),
        ("Restore", op(12)),
        ("Undo restored", op(4)),
        ("Redo restored", op(5)),
    ]


def paste():
    with (ROOT / "specification/rust.jsonl").open() as f:
        original = next(row for row in map(json.loads, f) if row["id"] == "P08-undo-redo")
    raw = original["steps"][1]["event"]["text"].encode()
    with Peer(ROOT / ".work/phase1/bin/release/paste-k1") as peer:
        split = raw.index(b"\r") + 1
        first = peer.call("C", raw[:split])
        last = peer.call("F", raw[split:])
        result = peer.call("N", last.body)
        if first.tag != "W" or last.body != raw or result.tag != "N":
            raise ValueError("paste failed")
        text = result.body.decode()
    steps = [
        ("Open", reset(original["initial"]["state"]["document"])),
        ("Begin", begin(1)),
        ("Paste", edit(0, 0, text)),
        ("Commit", commit(5, 1)),
        ("Undo", op(4)),
        ("Redo", op(5)),
    ]
    return steps, original


def show(use_paste):
    if not executable("release").exists():
        raise SystemExit("Build Phase 4 with phase4/check.py first")
    steps, fixture = paste() if use_paste else (branches(), None)
    actions = [a for _, a in steps]
    expected, _ = replay(oracle("release"), actions)
    result, _ = replay(executable("release"), actions)
    compare(expected, result)
    if fixture:
        for index in (3, 4, 5):
            h, _, _, text = result[index]
            recorded = fixture["steps"][index - 1]["state"]
            if (text.decode(), h[1], bool(h[3]), list(h[6:8])) != (
                recorded["document"],
                recorded["revision"],
                recorded["dirty"],
                recorded["grapheme_cursor"],
            ):
                raise ValueError(f"step {index} differs from Red's keyboard replay")
    print("K1 matched Red at every step.")
    print("Action           Rev  Dirty  Cursor  Mark  Node  Redo  Text")
    for (label, _), (h, _, _, text) in zip(steps, result, strict=True):
        cursor = f"{h[6]},{h[7]}"
        anchor = "-" if h[15] == 0xFFFFFFFF else str(h[15])
        branch = f"{h[12]}/{h[13]}" if h[13] else "-"
        print(
            f"{label:<16} {h[1]:>3}   {'yes' if h[3] else 'no ':3}  {cursor:>6}  {anchor:>4}  {h[9]:>4}  {branch:>4}  {text.decode()!r}"
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--paste",
        action="store_true",
        help="replay the Phase 1 multiline paste and keyboard undo/redo",
    )
    show(cli.parse_args().paste)
