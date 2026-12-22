"""Controlled peer to challenge the exit protocol without running user scripts."""

import json
import os
from pathlib import Path
import sys
import time

root = Path(__file__).parent
mode = (root / "scenario").read_text()


def frame(msg):
    data = json.dumps(msg).encode()
    return f"Content-Length: {len(data)}\r\n\r\n".encode() + data


def write(data):
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


stream = sys.stdin.buffer
while line := stream.readline():
    assert stream.readline() == b"\r\n"
    msg = json.loads(stream.read(int(line.split(b":")[1])))
    with (root / "log").open("a") as f:
        f.write(json.dumps(msg) + "\n")
    tag = msg["id"]
    if msg["op"] == "load":
        write(frame(dict(id=tag, commands=[], events=["file:saved"], before_exit=True)))
    elif msg["op"] == "event":
        if mode == "slow-save":
            time.sleep(2.3)
        write(frame(dict(id=tag, effects=[])))
    elif msg["op"] == "capture":
        answer = dict(id=tag, capture=True)
        if mode == "signal":
            (root / "capturing").touch()
            time.sleep(0.7)
            (root / "survived").touch()
            break
        if mode in ("hang", "slow-save", "many-workers"):
            time.sleep(8)
        elif mode == "no":
            answer["capture"] = False
        elif mode == "different":
            answer["id"] += 1
        elif mode == "extra":
            answer["owner"] = "other"
        elif mode == "nonbool":
            answer["capture"] = 1
        elif mode == "substitute":
            answer = dict(
                id=tag, call=1, method="SetStorage", params={"key": "latest", "value": {}}
            )
        elif mode == "broken":
            break
        elif mode == "orphan":
            if os.fork():
                os._exit(0)
            time.sleep(0.10)
        wire = frame(answer)
        if mode == "repeated":
            wire += wire
        elif mode == "partial":
            wire += b"C"
        write(wire)
        if mode == "orphan":
            time.sleep(0.65)
            (root / "survived").touch()
    elif msg["op"] == "exit":
        if mode == "many-workers":
            time.sleep(8)
        break
    else:
        raise ValueError("unexpected operation")
