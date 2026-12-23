"""Run the real worker. Hold a project picker turn or corrupt a panel reply in a temporary fixture."""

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
        if field == "missing":
            del p["panel"]
        elif field == "injected":
            p["panel"] = spec["binding"]
        elif field == "null":
            p["panel"] = None
        elif field == "duplicate":
            p["panel"] = [p["panel"]] * 2
        else:
            p["panel"][field] = "FORGED"
        return
    if stage == "close" and scenario.startswith("close-"):
        if scenario == "close-id":
            reply["id"] += 1
        if scenario == "close-effect":
            reply["effects"] = [["Print", "FORGED"]]
        if scenario == "close-nested":
            reply.update(call=1, method="SetStorage", params=dict(key="filters", value={}))
        return
    if stage != "panel" or not scenario.startswith("bad-"):
        return
    field = scenario[4:]
    p = reply["params"]
    if field in ("id", "call"):
        reply[field] += 1
    elif field in ("handle", "seq", "index", "turn", "request_id", "count", "width"):
        p[field] += 1
    elif field == "method":
        reply["method"] = "ProjectPreview"
    elif field == "unknown":
        p["rows"] = []
    elif field == "effect":
        reply["effects"] = [["Print", "FORGED"]]
    elif field == "nested":
        reply.update(method="SetStorage", params=dict(key="filters", value={}))
    elif field in ("title", "side", "panel_id"):
        p[field] = "FORGED"
    elif field == "focus":
        p[field] = False
    elif field == "type":
        p["focus"] = 1
    elif field == "float":
        p["turn"] = float(p["turn"])
    elif field == "missing":
        del p["width"]
    elif field == "crash":
        sys.exit(0)
    elif field == "stale":
        if p["turn"] > 1:
            p["turn"] -= 1
    elif field == "orphan":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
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
            if req.get("op") == "project_panel_close":
                stage = "close"
            alter(stage, reply)
            send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
