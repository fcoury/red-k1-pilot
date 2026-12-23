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
    if "breadcrumb_bar" not in msg:
        return
    active = msg["breadcrumb_bar"]
    if name == "unsolicited" and req.get("name") == "cursor:moved" and "sibling_bar" not in msg:
        msg["sibling_bar"] = active
        return
    if "sibling_bar" not in msg:
        return
    sibling = msg["sibling_bar"]
    if not sibling or not active:
        return
    (root / "paired").touch()
    if name.startswith("hold-") and not (root / "waiting").exists():
        active["segments"][-1]["text"] = "RETIRED"
        sibling["segments"][-1]["text"] = "OBSOLETE"
        hold()
        return
    if name == "crash":
        sys.exit(0)
    if name == "orphan":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
            time.sleep(0.004)
        time.sleep(0.08)
    if name == "request-id":
        msg["id"] += 1
    if name == "request":
        msg["breadcrumb_requests"] = []
    if name == "jump":
        msg["breadcrumb_jump"] = {}
    if name == "action":
        sibling["action"] = "jump"
    if name == "missing":
        del msg["sibling_bar"]
    if name == "missing-active":
        del msg["breadcrumb_bar"]
    if name == "partial":
        msg["sibling_bar"] = None
    if name == "single-null":
        msg["breadcrumb_bar"] = None
    if name == "swap":
        msg["breadcrumb_bar"], msg["sibling_bar"] = sibling, active
    if name == "duplicate-id":
        sibling["window_id"] = active["window_id"]
    if name == "wrong-id":
        sibling["window_id"] = 1234
    if name == "wrong-active":
        active["window_id"] = 1234
    if name == "wrong-document":
        sibling["document_id"] = active["document_id"]
    if name == "bad-active":
        active["document_id"] = sibling["document_id"]
    if name == "marker":
        sibling["marker"] = "bad"
    if name == "omitted":
        del sibling["window_id"]
    if name == "blank":
        sibling["segments"] = []
    if name == "legacy":
        del msg["sibling_bar"]
    marks = sibling["segments"]
    if name == "symbol":
        marks.append(dict(id="symbol:fake", text="secret", current=True))
    if name == "unknown":
        marks[0]["extra"] = 1
    if name == "duplicate":
        marks.append(marks[0])
    if name == "control":
        marks[0]["text"] = "\u001b[2J"
    if name == "bidi":
        marks[0]["text"] = "\u202e"
    if name == "bad-id":
        marks[0]["id"] = "jump:secret"
    if name == "large":
        marks[0]["text"] = "a" * 65537
    if name == "many":
        sibling["segments"] = marks * 150
    if name == "color":
        marks[-2]["fg"] = 0x1000000
    if name == "field":
        marks[-1]["action"] = "run"
    if name == "effect":
        msg["effects"] = [["OpenLocation", {}]]


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            with (root / "trace").open("a") as f:
                f.write(json.dumps(req) + "\n")
            send(vm.stdin, req)
            msg = read(vm.stdout)
            if msg is None:
                break
            change(msg, req)
            send(sys.stdout.buffer, msg)
            if (
                name
                in (
                    "hold-focus",
                    "hold-edit",
                    "hold-fixed",
                    "hold-return",
                    "hold-close",
                    "hold-resize",
                    "hold-resize-back",
                    "hold-switch",
                    "hold-reopen",
                )
                and (root / "release").exists()
            ):
                until = time.monotonic() + 4
                while not (root / "continue").exists() and time.monotonic() < until:
                    time.sleep(0.004)
    finally:
        vm.stdin.close()
        vm.stdout.close()
