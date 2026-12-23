"""Run the real worker. Hold a project picker turn or corrupt the saved mode in a temporary fixture."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
spec = json.loads((root / ".control").read_bytes())
scenario = spec["name"]


def read(stream):
    header = stream.readline()
    if not header:
        return None
    size = int(header.split(b":")[1])
    assert stream.readline() == b"\r\n"
    return json.loads(stream.read(size))


def send(stream, message):
    body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode()
    stream.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    stream.flush()


def hold():
    (root / ".waiting").touch()
    until = time.monotonic() + 8
    while not (root / ".release").exists():
        if time.monotonic() > until:
            sys.exit(0)
        time.sleep(0.005)


def alter(stage, reply):
    name = scenario
    if stage and name == "hold-" + stage:
        hold()
        return
    if reply.get("method") == "OpenPicker" and name.startswith("initial-"):
        info = reply["params"]["project_search"]
        if name == "initial-injected":
            info.update(toggle=spec["binding"], regex=True)
        elif name == "initial-removed":
            del info["toggle"]
        elif name == "initial-mode":
            info["regex"] = False
        elif name == "initial-extra":
            info["hidden"] = True
        elif name == "initial-alias":
            info["toggle"]["action"] = "toggle_hidden"
        elif name == "initial-no-mode":
            del info["regex"]
        elif name == "initial-key":
            info["toggle"]["key"] = "Ctrl-r"
        elif name == "initial-label":
            info["toggle"]["label"] = "Other"
        elif name == "initial-unknown":
            info["toggle"]["extra"] = True
        elif name == "initial-duplicate":
            info["toggle"] = [info["toggle"]] * 2
        return
    if stage == "timer" and name == "timer-mode":
        reply["params"]["regex"] = True
        return
    if stage != "toggle" or not name.startswith("bad-"):
        return
    p = reply["params"]
    field = name[4:]
    if field in ("id", "call"):
        reply[field] += 1
    elif field in ("seq", "handle", "request_id"):
        p[field] += 1
    elif field == "unknown":
        p["hidden"] = True
    elif field == "effect":
        reply["effects"] = [["Print", "FORGED"]]
    elif field == "nested":
        reply.update(method="SetStorage", params=dict(key="filters", value={}))
    elif field == "method":
        reply["method"] = "ProjectSearch"
    elif field == "crash":
        sys.exit(0)
    elif field == "regex":
        p[field] = not p[field]
    elif field == "missing":
        del p["regex"]
    elif field == "float":
        p["request_id"] = float(p["request_id"])
    elif field == "status":
        p[field] = "Type to search"
    elif field == "preview":
        p[field] = False
    elif field == "query":
        p[field] = "FORGED"
    elif field == "type":
        p["regex"] = 0
    elif field == "zero":
        p["request_id"] = 0
    elif field == "orphan":
        pid = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == pid:
            time.sleep(0.004)
        time.sleep(0.07)
    else:
        raise ValueError(field)


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            event = req.get("response", {}).get("value") or {}
            stage = event.get("kind") if isinstance(event, dict) else None
            with (root / ".trace").open("a") as f:
                f.write(json.dumps([time.monotonic(), req]) + "\n")
            send(vm.stdin, req)
            reply = read(vm.stdout)
            if reply is None:
                break
            alter(stage, reply)
            send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
