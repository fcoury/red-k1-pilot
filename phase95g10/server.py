"""Disposable reference server. Replies are loaded only from the isolated fixture."""

import json
from pathlib import Path
import select
import sys
import time

root = Path(__file__).resolve().parent
pending = {}
seq = 0
uri = None
stream = sys.stdin.buffer.raw


def send(**message):
    data = json.dumps(dict(jsonrpc="2.0", **message), ensure_ascii=False).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


def read():
    global seq, uri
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
        options = message["params"]["capabilities"].get("textDocument", {}).get("references", {})
        (root / "client").write_text(json.dumps(options))
        send(
            id=message["id"],
            result=dict(
                capabilities={
                    "referencesProvider": not (root / "unsupported").exists(),
                    "textDocumentSync": 1,
                }
            ),
        )
    elif method == "textDocument/didOpen":
        uri = message["params"]["textDocument"]["uri"]
        (root / "opened").write_text(uri)
    elif method == "textDocument/references":
        assert uri is not None and "position" in message["params"]
        pending[seq] = (message["id"], uri)
        path = root / f"request-{seq}"
        tmp = root / "request.tmp"
        tmp.write_text(json.dumps(dict(message, received_ns=time.monotonic_ns())))
        tmp.replace(path)
        seq += 1
    elif method == "$/cancelRequest":
        (root / "cancel").write_text(json.dumps(message["params"]["id"]))
        (root / f"cancel-{message['params']['id']}").touch()
    elif method == "shutdown":
        send(id=message["id"], result=None)
    elif method == "exit":
        sys.exit(0)


step = 0
while True:
    gate = root / f"progress-{step}"
    if uri and gate.exists():
        for params in json.loads(gate.read_bytes()):
            send(method="$/progress", params=params)
        (root / f"progress-sent-{step}").touch()
        step += 1
    if select.select([stream], [], [], 0.01)[0]:
        read()
    for index, (key, target) in list(pending.items()):
        path = root / f"response-{index}"
        if path.exists():
            value = json.loads(path.read_text().replace('"$uri"', json.dumps(target)))
            if value.get("exit"):
                sys.exit(0)
            if value.get("stray"):
                send(id=key + 10000, result=value.pop("stray"))
            send(id=key, **value)
            del pending[index]
            (root / f"sent-{index}").touch()
