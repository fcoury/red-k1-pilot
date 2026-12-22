#!/usr/bin/env python3
"""Test fixture. Use only with the harness's temporary working directory."""

import json
from pathlib import Path
import sys
import time

root = Path(__file__).parent
channel = sys.stdin.buffer
out = sys.stdout.buffer


def send(msg):
    body = json.dumps(msg).encode()
    frame = f"Content-Length: {len(body)}\r\n\r\n".encode() + body
    out.write(frame[:9])
    out.flush()
    time.sleep(0.004)
    out.write(frame[9:])
    out.flush()


while True:
    line = channel.readline()
    if not line:
        break
    size = int(line.split(b":")[1])
    if channel.readline() != b"\r\n":
        raise ValueError("framing")
    data = json.loads(channel.read(size))
    i = data["id"]
    if data["op"] == "load":
        owner = data["owner"]
        send(
            dict(
                id=i,
                commands=[dict(name=owner, arguments=False, agent=True)],
                events=["file:saved"],
            )
        )
        continue
    with (root / "requests.jsonl").open("a") as f:
        f.write(json.dumps(data) + "\n")
    if data["op"] == "event":
        send(dict(id=i, effects=[["Print", "saved"]]))
        continue
    if owner in ("Wait", "Late", "Timeout"):
        deadline = time.monotonic() + 6
        while not (root / "release").exists() and time.monotonic() < deadline:
            time.sleep(0.01)
    if owner == "Crash":
        sys.exit(3)
    if owner == "Impure":
        send(dict(id=i, result=1, effects=[["Print", "leaked"]]))
    elif owner == "Unexpected":
        send(dict(id=i, effects=[["Print", "leaked"], ["Update", "invalid"]]))
    elif owner == "Agent":
        send(dict(id=i, result=5))
    else:
        send(dict(id=i + int(owner == "WrongId"), effects=[["Print", "worker " + owner]]))
