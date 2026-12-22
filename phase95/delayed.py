#!/usr/bin/env python3
"""Local VM stand-in that yields at the editor/guest request boundary."""

from pathlib import Path
import json
import sys
import time

root = Path(__file__).parent
source = sys.stdin.buffer
dest = sys.stdout.buffer


def read():
    line = source.readline()
    if not line:
        sys.exit(0)
    length = int(line.split(b":")[1])
    if source.readline() != b"\r\n":
        raise ValueError("framing")
    return json.loads(source.read(length))


def send(value):
    data = json.dumps(value).encode()
    dest.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    dest.flush()


load = read()
name = load["owner"]
send(dict(id=load["id"], commands=[dict(name=name, agent=True, arguments=False)], events=[]))
while True:
    request = read()
    serial = request["id"]
    (root / "started").touch()
    until = time.monotonic() + 6
    while not (root / "release").exists() and time.monotonic() < until:
        time.sleep(0.005)
    pos = dict(line=0, character=0)
    options = dict(expected_revision=0, edits=[dict(text="WRONG", range=dict(start=pos, end=pos))])
    send(
        dict(
            id=serial + int(name == "BadId"),
            call=2 if name == "BadCall" else 1,
            method="DocumentApply",
            params=options,
        )
    )
    response = read()
    (root / "answer.json").write_text(json.dumps(response))
    message = response["response"].get("error", "accepted")
    send(dict(id=serial, effects=[["Print", message]]))
