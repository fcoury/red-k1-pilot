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


def alter(msg):
    active = msg.get("breadcrumb_bar")
    sibling = msg.get("sibling_bar")
    if not active or not sibling:
        return
    if name == "swap":
        msg["sibling_bar"], msg["breadcrumb_bar"] = active, sibling
    if name == "window":
        sibling["window_id"] = active["window_id"]
    if name == "document":
        sibling["document_id"] = active["document_id"]
    if name == "action":
        sibling["segments"][-1]["action"] = "jump:forged"
    if name == "jump":
        msg["breadcrumb_jump"] = None
    if name == "partial":
        msg["sibling_bar"] = None
    if name == "missing":
        del msg["sibling_bar"]
    if name == "control":
        sibling["segments"][-1]["text"] = "bad\x1b[2J"
    if name == "inactive":
        sibling["segments"][-1]["current"] = False
    if name == "extra":
        sibling["segments"][-1]["fg"] = 1
    if name == "duplicate":
        sibling["segments"].append(sibling["segments"][-1])
    if name == "inject":
        active["segments"].append(dict(id="symbol:forged", text="FORGED", current=True))
    if name == "dead":
        sys.exit(0)
    if name == "orphan":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
            time.sleep(0.004)
        time.sleep(0.075)
    group = msg.get("breadcrumb_requests", [])
    if group:
        item = group[-1]
        if name == "unlisted":
            item.update(buffer_index=2, document_id=3)
        if name == "revision":
            item["revision"] += 1
        if name == "wrong-doc":
            item["document_id"] += 1
        if name == "wrong-file":
            item["buffer_index"] += 1
        if name == "negative":
            item["buffer_index"] = -1
        if name == "repeat":
            group.append(dict(item, request_id=item["request_id"] + 1))
        if name == "replay":
            item["request_id"] = 1
        if name == "foreign":
            item["path"] = "../bad"
        if name == "extra-requests":
            group.extend([item] * 4)
    if (
        name.startswith("hold-")
        and not (root / "waiting").exists()
        and any(s.get("text", "").endswith(" scale") for s in active["segments"])
    ):
        active["segments"][-1]["text"] = "OBSOLETE"
        sibling["segments"][-1]["text"] = "RETIRED"
        hold()


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            with (root / "trace").open("a") as log:
                log.write(json.dumps(req) + "\n")
            send(vm.stdin, req)
            msg = read(vm.stdout)
            if msg is None:
                break
            alter(msg)
            send(sys.stdout.buffer, msg)
            if name.startswith("hold-") and (root / "release").exists():
                until = time.monotonic() + 4
                while not (root / "continue").exists() and time.monotonic() < until:
                    time.sleep(0.005)
    finally:
        vm.stdin.close()
        vm.stdout.close()
