"""Hold a real event until the editor starts a different search."""

import json
from pathlib import Path
import sys
import time


def send(value):
    body = json.dumps(value).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    sys.stdout.buffer.flush()


root = Path(__file__).parent
stream = sys.stdin.buffer
first = True
while line := stream.readline():
    assert stream.readline() == b"\r\n"
    msg = json.loads(stream.read(int(line.split(b":")[1])))
    key = msg["id"]
    if msg.get("op") == "load":
        send(dict(id=key, commands=[], events=["search:highlighted"]))
    elif msg.get("op") == "event" and first:
        first = False
        assert "term" not in msg["payload"]
        (root / "waiting").touch()
        until = time.monotonic() + 5
        while not (root / "release").exists():
            assert time.monotonic() < until
            time.sleep(0.005)
        send(dict(id=key, call=1, method="ClearSearchHighlight", params={}))
    elif "response" in msg:
        (root / "reply").write_text(json.dumps(msg))
        send(dict(id=key, effects=[["Print", "delivered"]]))
    else:
        send(dict(id=key, effects=[]))
