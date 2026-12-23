"""A disposable relay for holding and altering real inlay callbacks."""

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


def change(msg):
    if name == "hold-load" and "commands" in msg:
        hold()
    if "inlay_requests" in msg:
        if name == "hold-ready":
            hold()
        values = msg["inlay_requests"]
        if name == "range":
            values[0]["range"]["end"]["line"] += 1
        if name == "column":
            values[0]["range"]["start"]["character"] = 2
        if name == "first-id":
            values[0]["request_id"] = 0
        if name == "duplicate":
            values.append(values[0])
        if name == "extra-request":
            values[0]["uri"] = "foreign"
        if name == "forged-uri":
            values[0]["range"]["start"]["uri"] = "file:///trap.rs"
    if "inlay_marks" not in msg:
        return
    p = msg["inlay_marks"]
    if name == "die":
        sys.exit(0)
    if name == "hold" and not (root / "waiting").exists():
        hold()
    if name == "missing":
        del msg["inlay_marks"]
    if name == "stale":
        p["request_id"] += 1
    if name == "wrong-id":
        msg["id"] += 1
    if name == "extra":
        msg["decorations"] = []
    if name == "empty-forged":
        p["items"] = [
            dict(
                buffer_index=0,
                line=1,
                text=" => FORGED",
                fg=0x313138,
                italic=True,
                bold=False,
                priority=1001,
            )
        ]
    if not p["items"]:
        return
    row = p["items"][0]
    fields = {
        "buffer": ("buffer_index", 1),
        "line": ("line", 40),
        "priority": ("priority", 0),
        "color": ("fg", 0xFFFFFF),
        "bold": ("bold", True),
        "italic": ("italic", False),
        "anchor": ("anchor", "column"),
        "control": ("text", "\x1b[2J"),
        "newline": ("text", "a\nb"),
        "oversize": ("text", "x" * 65537),
        "unicode-break": ("text", "x\u2028y"),
    }
    if name in fields:
        k, v = fields[name]
        row[k] = v
    if name == "repeated":
        p["items"].append(row)
    if name == "too-many":
        p["items"] = p["items"] * 65


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            with (root / "trace").open("a") as log:
                log.write(json.dumps(req) + "\n")
            send(vm.stdin, req)
            msg = read(vm.stdout)
            if msg is None:
                break
            change(msg)
            send(sys.stdout.buffer, msg)
    finally:
        vm.stdin.close()
        vm.stdout.close()
