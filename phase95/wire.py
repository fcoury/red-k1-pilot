"""Run the unmodified Red template through the actual VM with controlled replies."""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baseline import ROOT, WORK, PROFILES, environment, encode
from fixtures import TEMPLATE


def frame(msg):
    body = encode(msg)
    return f"Content-Length: {len(body)}\r\n\r\n".encode() + body


def run(exe, rows):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        proc = subprocess.run(
            [exe],
            cwd=d,
            env=environment(Path(d)),
            input=b"".join(map(frame, rows)),
            capture_output=True,
            timeout=6,
            check=True,
        )
    stream = BytesIO(proc.stdout)
    messages = []
    while header := stream.readline():
        size = int(header.split(b":")[1])
        if stream.readline() != b"\r\n":
            raise ValueError("bad framing")
        messages.append(json.loads(stream.read(size)))
    return messages


def check(exe):
    load = dict(id=1, op="load", language="lua", source=TEMPLATE.read_text(), owner="edit")
    mark = dict(id=2, op="command", name="MarkDocument", args="", info={})
    snap = dict(
        id=2,
        call=1,
        response=dict(
            ok=True, document=dict(buffer_index=0, path="doc.md", revision=0, text="雪\n")
        ),
    )
    applied = dict(id=2, call=2, response=dict(ok=True, revision=1, transaction_id="unique"))
    unmark = dict(id=3, op="command", name="UnmarkDocument", args="", info={})
    undone = dict(id=3, call=1, response=dict(ok=True, revision=2))
    init, read, edit, done, undo, final = run(exe, [load, mark, snap, applied, unmark, undone])
    if read != dict(id=2, call=1, method="DocumentSnapshot", params={}):
        raise ValueError(read)
    zero = dict(line=0, character=0)
    params = dict(
        path="doc.md",
        expected_revision=0,
        label="Mark document",
        edits=[dict(range=dict(start=zero, end=zero), expected_text="", text="✓ ")],
    )
    if edit != dict(id=2, call=2, method="DocumentApply", params=params):
        raise ValueError(edit)
    if undo != dict(
        id=3, call=1, method="DocumentUndo", params=dict(path="doc.md", transaction_id="unique")
    ):
        raise ValueError(undo)
    if done != dict(id=2, effects=[]) or final != dict(id=3, effects=[]):
        raise ValueError("expected effect-free completion")
    blocked = dict(id=2, call=1, response=dict(ok=False, error="Document access denied"))
    if run(exe, [load, mark, blocked]) != [
        init,
        read,
        dict(id=2, effects=[["PrintWarning", "MarkDocument: Document access denied"]]),
    ]:
        raise ValueError("denial was not propagated")
    if run(exe, [load, mark, {**snap, "call": 2}]) != [
        init,
        read,
        dict(id=2, effects=[], error="Plugin command failed"),
    ]:
        raise ValueError("late response was accepted")


if __name__ == "__main__":
    for mode in PROFILES:
        check(ROOT / ".work/phase9" / mode / "red-k1-plugins")
        print(mode, "original Lua, nested frames, denial and stale reply passed")
