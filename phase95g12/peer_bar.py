"""A disposable relay for holding and altering real breadcrumb callbacks."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
spec = json.loads((root / "control").read_bytes())
name = spec["scenario"]


def read(stream):
    header = stream.readline()
    if not header:
        return None
    size = int(header.split(b":")[1])
    assert stream.readline() == b"\r\n"
    return json.loads(stream.read(size))


def send(stream, value):
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    stream.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    stream.flush()


def hold():
    (root / "waiting").touch()
    until = time.monotonic() + 6
    while not (root / "release").exists():
        if time.monotonic() > until:
            sys.exit(0)
        time.sleep(0.004)


def change(msg, req):
    if name == "activation" and "commands" in msg:
        hold()
    if "breadcrumb_bar" not in msg:
        return
    if name in ("delayed", "delay-switch", "late-reload") and not (root / "waiting").exists():
        hold()
    if name == "dead":
        sys.exit(0)
    if name == "stray":
        msg["inlay_marks"] = {}
    if name == "id":
        msg["id"] += 1
    p = msg["breadcrumb_bar"]
    if name == "missing":
        del msg["breadcrumb_bar"]
    if name == "window":
        p["window_id"] += 1
    if name == "document":
        p["document_id"] += 1
    if name == "marker":
        p["marker"] = "bad"
    if name == "bar-action":
        p["action"] = "open"
    items = p["segments"]
    if name == "duplicate":
        items.append(items[0])
    if name == "many":
        p["segments"] = items * 130
    if name == "huge":
        items[0]["text"] = "x" * 65537
    if name == "color":
        items[0]["fg"] = 0
    if name == "big-rgb":
        items[-2]["fg"] = 16777216
    if name == "negative":
        items[-2]["fg"] = -1
    if name == "folder-id":
        items[0]["id"] = "directory:-1:sub"
    if name == "bad-separator":
        items[1]["id"] = "separator:3"
    if name == "symbol":
        items[-1]["id"] = "symbol:root"
    if name == "role":
        items[-1]["action"] = "call"
    if name == "control":
        items[-1]["text"] = "bad\x1b[2J"
    if name == "bidi":
        items[-1]["text"] = "abc\u202e"
    if name == "blank-label":
        items[-1]["text"] = ""
    if name == "empty-id":
        items[-1]["id"] = ""
    if name == "hold-motion" and req.get("name") == "cursor:moved":
        hold()
    if name == "departed":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
            time.sleep(0.005)
        time.sleep(0.09)


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            with (root / "trace").open("a") as log:
                log.write(json.dumps(req) + "\n")
            send(vm.stdin, req)
            msg = read(vm.stdout)
            if msg is None:
                break
            change(msg, req)
            send(sys.stdout.buffer, msg)
            if name == "retire" and "breadcrumb_bar" in msg:
                hold()
                sys.exit(0)
    finally:
        vm.stdin.close()
        vm.stdout.close()
