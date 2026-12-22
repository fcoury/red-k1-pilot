"""Disposable peer used to hold and corrupt editor:ready requests."""

import json
import os
from pathlib import Path
import sys
import time


def send(value):
    data = json.dumps(value).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


root = Path(__file__).parent
stream = sys.stdin.buffer
mode = (root / "scenario").read_text()
while header := stream.readline():
    assert stream.readline() == b"\r\n"
    msg = json.loads(stream.read(int(header.split(b":")[1])))
    key = msg["id"]
    if msg.get("op") == "load":
        send(dict(id=key, commands=[], events=["editor:ready"]))
    elif msg.get("op") == "event":
        if mode == "no-read":
            send(dict(id=key, call=1, method="RestoreEditorState", params=dict(key="latest")))
        else:
            send(dict(id=key, call=1, method="GetStorage", params=dict(key="latest")))
    elif msg["call"] == 1 and mode != "no-read":
        assert msg["response"]["ok"]
        (root / "waiting").touch()
        until = time.monotonic() + 4
        while not (root / "release").exists():
            assert time.monotonic() < until
            time.sleep(0.005)
        if mode == "departed":
            # Leave an inherited output descriptor and malformed suffix.
            # The editor must retire the entire worker group.
            if os.fork():
                os._exit(0)
            time.sleep(0.08)
            body = json.dumps(
                dict(id=key, call=2, method="RestoreEditorState", params={"key": "latest"})
            ).encode()
            sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body + b"C")
            sys.stdout.buffer.flush()
            time.sleep(0.6)
            (root / "survived").touch()
            os._exit(0)
        params = dict(key="latest")
        if mode == "forge":
            params["owner"] = "other"
        send(dict(id=key, call=2, method="RestoreEditorState", params=params))
    else:
        (root / "answer").write_text(json.dumps(msg["response"]))
        send(dict(id=key, effects=[["Print", "finished"]]))
