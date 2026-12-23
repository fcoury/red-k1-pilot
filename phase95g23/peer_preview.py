"""Run the real worker. Hold a project picker turn or corrupt a preview reply in a temporary fixture."""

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
    if stage and scenario == "hold-" + stage:
        hold()
        return
    if reply.get("method") == "OpenPicker" and scenario.startswith("initial-"):
        p = reply["params"]["project_search"]
        field = scenario[8:]
        if field == "unknown":
            p["preview"]["extra"] = True
        elif field == "null":
            p["preview"] = None
        elif field == "array":
            p["preview"] = [p["preview"]]
        elif field == "missing":
            del p["preview"]["key"]
        else:
            p["preview"][field] = "forged"
        return
    if stage in ("timer", "toggle") and scenario == "lie-" + stage:
        reply["params"]["preview"] = not reply["params"]["preview"]
        return
    if stage != "preview" or not scenario.startswith("bad-"):
        return
    field = scenario[4:]
    p = reply["params"]
    if field in ("id", "call"):
        reply[field] += 1
    elif field in ("handle", "seq", "index", "turn", "request_id", "count"):
        p[field] += 1
    elif field == "method":
        reply["method"] = "ProjectUpdate"
    elif field == "unknown":
        p["items"] = []
    elif field == "effect":
        reply["effects"] = [["Print", "FORGED"]]
    elif field == "nested":
        reply.update(method="SetStorage", params=dict(key="filters", value={}))
    elif field == "status":
        p[field] = "FORGED"
    elif field == "visible":
        p[field] = not p[field]
    elif field == "type":
        p["visible"] = 0
    elif field == "float":
        p["turn"] = float(p["turn"])
    elif field == "missing":
        del p["visible"]
    elif field == "crash":
        sys.exit(0)
    elif field == "stale":
        if p["turn"] > 1:
            p["turn"] -= 2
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
