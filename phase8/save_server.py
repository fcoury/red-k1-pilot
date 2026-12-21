#!/usr/bin/env python3
"""Delay initialize until the terminal has displayed the actions under test."""

import json
from pathlib import Path
import sys
import time

root = Path(__file__).parent
sync = json.loads((root / "options.json").read_bytes())["sync"]
stream = sys.stdin.buffer


def reply(request, result):
    body = json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    sys.stdout.buffer.flush()


while True:
    size = None
    for line in iter(stream.readline, b"\r\n"):
        if not line:
            sys.exit(0)
        key, value = line.split(b":", 1)
        if key.lower() == b"content-length":
            size = int(value)
    if size is None or not 0 < size <= 4 * 1024 * 1024:
        raise ValueError("invalid message size")
    msg = json.loads(stream.read(size))
    method = msg["method"]
    with (root / "events.jsonl").open("ab") as log:
        log.write(json.dumps(msg).encode() + b"\n")
    if method == "initialize":
        deadline = time.monotonic() + 5
        while not (root / "release").is_file():
            if time.monotonic() >= deadline:
                raise TimeoutError("editor stalled before initialize response")
            time.sleep(0.005)
        reply(msg, {"capabilities": {"textDocumentSync": sync}})
    elif method == "exit":
        break
    elif "id" in msg:
        reply(msg, None)
