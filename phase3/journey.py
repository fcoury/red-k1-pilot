"""Exercise all three K1 modules using the original Red multiline paste trace."""

import json
from pathlib import Path
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, verify
from cases import reset, edit, op
from check import executable
from freeze import oracle
from harness import compare, replay

sys.path.insert(0, str(ROOT / "phase1"))
from transport import Peer


def journey():
    verify()
    with (ROOT / "specification/rust.jsonl").open() as source:
        original = next(row for row in map(json.loads, source) if row["id"] == "P08-undo-redo")
    initial = original["initial"]["state"]["document"]
    paste = original["steps"][1]
    payload = paste["event"]["text"].encode()
    state = paste["state"]
    with Peer(ROOT / ".work/phase1/bin/release/paste-k1") as peer:
        split = peer.call("S", payload)
        if split.tag != "S" or split.body != struct.pack("<cI", b"P", len(payload)):
            raise ValueError("incorrect single paste")
        raw = peer.call("P", payload)
        if raw.tag != "P" or raw.body != payload:
            raise ValueError("incorrect raw text")
        # Repeat as two chunks to put CR and LF on different sides of a request boundary.
        cr = payload.index(b"\r") + 1
        pending = peer.call("C", payload[:cr])
        complete = peer.call("F", payload[cr:])
        if (
            pending.tag != "W"
            or pending.pending != cr
            or complete.tag != "P"
            or complete.body != raw.body
        ):
            raise ValueError("chunked and plain paste disagreed")
        reply = peer.call("N", complete.body)
        text = reply.body.decode()
        if reply.tag != "N" or text != state["effects"][1]["normalized"]:
            raise ValueError("unexpected newline normalization")
    steps = [reset(initial), op(4), edit(0, 0, text), op(8, len(reply.body)), op(5)]
    data, _ = replay(executable("release"), steps)
    compare(replay(oracle("release"), steps)[0], data)
    header, live, saved = data[-1]
    if (live.decode(), header[1], bool(header[3]), saved.decode()) != (
        state["document"],
        state["revision"],
        state["dirty"],
        initial,
    ):
        raise ValueError("buffer state diverged from Red")
    line, column = data[3][0][8:10]
    # This fixture contains no multi-scalar graphemes. Other documents need an
    # explicit scalar-to-grapheme conversion at the cursor boundary.
    if [column, line] != state["grapheme_cursor"]:
        raise ValueError("unexpected endpoint")
    print(f"Paste normalized {payload!r} to {text!r}")
    print(
        f"Snapshot {initial!r}   Current {live.decode()!r}   Revision {header[1]}   Dirty {bool(header[3])}"
    )
    print(f"Endpoint at line {line}, scalar column {column} matches the Red fixture.", flush=True)
    subprocess.run(
        [sys.executable, "-B", ROOT / "phase2/show.py", "--width", "8", live.decode()], check=True
    )


if __name__ == "__main__":
    journey()
