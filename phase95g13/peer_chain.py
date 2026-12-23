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
    if "breadcrumb_requests" in msg:
        group = msg["breadcrumb_requests"]
        if name == "doc":
            group[-1]["document_id"] += 1
        if name == "buffer":
            group[0]["buffer_index"] += 1
        if name == "revision":
            group[0]["revision"] += 1
        if name == "duplicate":
            group.append(group[-1])
        if name == "replay":
            group[-1]["request_id"] = group[0]["request_id"]
        if name == "bad-id":
            group[0]["request_id"] = 0
        if name == "foreign":
            group[0]["uri"] = "file:///unauthorized"
        if name == "late-ready" and not (root / "waiting").exists():
            hold()
    if msg.get("method") == "SymbolChain":
        if name == "wrong-call":
            msg["call"] += 1
        if name == "wrong-owner":
            msg["id"] += 1
        if name == "cycle":
            msg["params"]["candidates"][0][0] = 1
        if name == "negative":
            msg["params"]["line"] = -1
        if name == "invalid":
            msg["params"]["candidates"][0].append(5)
        if name == "bad-parent":
            msg["params"]["candidates"][0][0] = 99
        if name == "extra":
            msg["params"]["token"] = "unknown"
        if name == "huge":
            msg["params"]["candidates"] = [msg["params"]["candidates"][0]] * 4097
        if name == "hold-helper" and not (root / "waiting").exists():
            hold()
    bar = msg.get("breadcrumb_bar")
    if not bar:
        return
    if name == "ungranted" and req.get("name") == "editor:ready":
        bar["segments"].append(dict(id="symbol:forged", text="FORGED", current=True))
        return
    marks = [s for s in bar["segments"] if s["id"].startswith("symbol:")]
    if not marks:
        return
    if name in ("hold", "hold-switch", "hold-edit") and not (root / "waiting").exists():
        hold()
    if name == "dead":
        sys.exit(0)
    if name == "document":
        bar["document_id"] += 1
    if name == "window":
        bar["window_id"] += 1
    if name == "action":
        marks[-1]["action"] = "jump:1:forged"
    if name == "spoof":
        marks[-1]["fg"] = 0
    if name == "control":
        marks[-1]["text"] = "\x1b[2J"
    if name == "bidi":
        marks[-1]["text"] = "\u202e"
    if name == "empty-id":
        marks[-1]["id"] = "symbol:"
    if name == "oversize":
        marks[-1]["text"] = "x" * 65537
    if name == "missing":
        del marks[-1]["current"]
    if name == "inactive":
        marks[-1]["current"] = False
    if name == "duplicate-label":
        bar["segments"].append(marks[-1])
    if name == "wrong-type":
        marks[-1]["current"] = 1
    if name == "service":
        msg["method"] = "OpenLocation"
    if name == "orphan":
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
            if name == "retire" and any(
                s["id"].startswith("symbol:")
                for s in (msg.get("breadcrumb_bar") or {}).get("segments", [])
            ):
                hold()
                sys.exit(0)
    finally:
        vm.stdin.close()
        vm.stdout.close()
