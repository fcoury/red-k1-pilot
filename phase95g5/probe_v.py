"""Disposable peer for holding, forging or corrupting a single viewport reply."""

import json
from pathlib import Path
import sys
import time


def send(value):
    data = json.dumps(value).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


root = Path(__file__).parent
scenario = (root / "scenario").read_text()
stream = sys.stdin.buffer
entry = dict(
    buffer_index=0,
    line=1,
    column=0,
    text="│",
    fg=12345,
    bold=True,
    italic=False,
    priority=8,
    repeat_linebreak=False,
)
while header := stream.readline():
    assert stream.readline() == b"\r\n"
    msg = json.loads(stream.read(int(header.split(b":")[1])))
    key = msg["id"]
    assert ("view" in msg) == (scenario != "forged")
    if msg.get("op") == "load":
        send(dict(id=key, commands=[], events=["editor:ready"]))
        continue
    assert msg["op"] == "event" and msg["name"] == "editor:ready"
    if scenario in ("switch", "edit", "return", "unload"):
        (root / "waiting").touch()
        until = time.monotonic() + 3
        while not (root / "release").exists():
            assert time.monotonic() < until
            time.sleep(0.005)
    entries = [entry]
    if scenario == "control":
        entries.append(dict(entry, text="\x1b[H"))
    if scenario == "extra":
        entries.append(dict(entry, anchor="line"))
    if scenario == "negative":
        entries.append(dict(entry, column=-1))
    if scenario == "count":
        entries *= 513
    if scenario == "bytes":
        entries.append(dict(entry, text=" " * 65536))
    if scenario == "color":
        entries.append(dict(entry, fg=0x1000000))
    if scenario == "glyph":
        entries.append(dict(entry, text="X"))
    if scenario == "nonspace":
        entries = [dict(entry, line=0)]
    send(dict(id=key, effects=[["Print", "finished"]], decorations=entries))
    if scenario == "dead":
        while not (root / "release").exists():
            time.sleep(0.005)
        break
