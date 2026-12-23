"""Disposable stdio LSP peer controlled by numbered files in its private directory."""

import json
from pathlib import Path
import select
import sys

root = Path(__file__).resolve().parent
seq = 0
opened = False
stream = sys.stdin.buffer.raw


def send(**message):
    data = json.dumps(dict(jsonrpc="2.0", **message), ensure_ascii=False).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


def read():
    global opened
    headers = {}
    while line := stream.readline():
        if line == b"\r\n":
            break
        k, v = line.decode().split(":", 1)
        headers[k.lower()] = v.strip()
    if not headers:
        sys.exit(0)
    data = bytearray()
    length = int(headers["content-length"])
    while len(data) < length:
        chunk = stream.read(length - len(data))
        if not chunk:
            sys.exit(1)
        data.extend(chunk)
    message = json.loads(data)
    method = message.get("method")
    if method == "initialize":
        options = message["params"]["capabilities"].get("window", {})
        (root / "negotiated").write_text(json.dumps(options))
        send(id=message["id"], result=dict(capabilities={"textDocumentSync": 1}))
    elif method == "textDocument/didOpen" and not opened:
        opened = True
        (root / "opened").touch()
        send(id=101, method="window/workDoneProgress/create", params=dict(token="project"))
    elif method == "shutdown":
        send(id=message["id"], result=None)
    elif method == "exit":
        sys.exit(0)
    elif method is None and message.get("id") == 101:
        pending = root / "reply"
        pending.write_text(json.dumps(message))
        pending.replace(root / "answer")


while True:
    if select.select([stream], [], [], 0.01)[0]:
        read()
    path = root / f"step-{seq}"
    if opened and path.is_file():
        for item in json.loads(path.read_bytes()):
            send(method="$/progress", params=item)
        (root / f"sent-{seq}").touch()
        seq += 1
