"""A disposable relay for holding and altering real search callbacks."""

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
    if method == "WorkspaceQuery":
        if name == "delay":
            p["delay_ms"] = 0
        if name == "echo":
            p["query"] = "unseen"
        if name == "timer":
            p["timer_id"] = "forged"
    if method == "WorkspaceSymbols":
        if name == "changed-query":
            p["query"] = "unknown"
        if name == "replay":
            p["request_id"] = 1
        if name == "not-busy":
            p["busy"] = False
    if method == "UpdatePickerItems":
        if name in ("hold", "race", "slow", "die") and p["request_id"] == 2 and "timer_id" not in p:
            if name == "die":
                sys.exit(0)
            hold()
        if name == "batch" and "timer_id" in p:
            hold()
        if name == "count":
            p["status"] = "55 symbols"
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
        if name == "forged-target":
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
