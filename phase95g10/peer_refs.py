"""A disposable relay for holding and altering real reference callbacks."""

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
    p = msg.get("params", {})
    method = msg.get("method")
    if method == "ReferenceDone":
        if name in ("forced-jump", "no-jump"):
            p["jump"] = not p["jump"]
        if name == "extra-finish":
            p["path"] = "other.rs"
        if name == "hold-jump":
            hold()
    if method == "UpdatePickerItems":
        if name in ("hold", "die") and "timer_id" not in p:
            if name == "die":
                sys.exit(0)
            hold()
        if name == "batch" and "timer_id" in p:
            hold()
        if name == "search-path":
            p["items"][0]["search_path"] = "forged"
        if name == "timer":
            p["next_timer_id"] = "later"
        if name == "request":
            p["request_id"] = 2
        if name == "item-id":
            p["items"][0]["id"] = "other"
        if name == "count":
            p["status"] = "55 references"
        if name == "seq":
            p["seq"] += 1
        if name == "handle":
            p["handle"] += 1
        if name == "id":
            msg["id"] += 1
        if name == "call":
            msg["call"] += 1
        if name == "uri":
            p["items"][0]["preview"]["path"] = "other.rs"
        if name == "label":
            p["items"][0]["label"] = "unknown"
        if name == "kind":
            p["items"][0]["symbol"]["kind"] = "Class"
        if name == "position":
            p["items"][0]["preview"]["line"] = 1
        if name == "busy":
            p["busy"] = True
        if name == "offset":
            p["offset"] = 7
        if name == "metadata":
            p["items"][0]["owner"] = "extra"
    if method == "OpenLocation":
        (root / "target").write_text(json.dumps(p))
        if name in ("forged-target", "forged-auto"):
            p["location"].update(path="other.rs", line=1)
        if name == "orphan":
            parent = os.getpid()
            if os.fork():
                os._exit(0)
            while os.getppid() == parent:
                time.sleep(0.001)
            time.sleep(0.075)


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
            if name == "duplicate" and msg.get("method") == "UpdatePickerItems":
                send(sys.stdout.buffer, msg)
    finally:
        vm.stdin.close()
        vm.stdout.close()
