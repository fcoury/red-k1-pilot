"""Run the real worker. Hold a project picker turn or alter visibility acknowledgments in a temporary fixture."""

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
        info = reply["params"]["project_search"]
        field = scenario[8:]
        if field == "injected":
            info.update(hidden=False, visibility=spec["visibility"], reset=spec["reset"])
        elif field == "hidden":
            info["hidden"] = True
        elif field == "type":
            info["hidden"] = 0
        elif field == "missing":
            del info["hidden"]
        elif field == "alias":
            info["visibility"] = info["reset"]
        elif field == "duplicate":
            info["visibility"] = [info["visibility"]] * 2
        elif field == "no-reset":
            del info["reset"]
        elif field == "no-visibility":
            del info["visibility"]
        else:
            name, kind = field.split("-")
            info[name][kind] = "FORGED"
        return
    if stage == "timer" and scenario.startswith("timer-"):
        p = reply["params"]
        if scenario == "timer-missing":
            del p["hidden"]
        if scenario == "timer-forged":
            p["hidden"] = True
        if scenario == "timer-type":
            p["hidden"] = 0
        if scenario == "timer-injected":
            p["hidden"] = False
        return
    if stage != "filter" or not scenario.startswith("bad-"):
        return
    field = scenario[4:]
    p = reply["params"]
    if field in ("id", "call"):
        reply[field] += 1
    elif field in ("seq", "request_id", "handle"):
        p[field] += 1
    elif field == "method":
        reply["method"] = "ProjectUpdate"
    elif field == "unknown":
        p["follow"] = True
    elif field == "nested":
        reply.update(method="SetStorage", params=dict(key="filters", value={}))
    elif field == "effect":
        reply["effects"] = [["Print", "FORGED"]]
    elif field == "crash":
        sys.exit(0)
    elif field in ("regex", "hidden", "preview"):
        p[field] = not p[field]
    elif field == "action":
        p[field] = "reset_filters"
    elif field == "no-action":
        del p["action"]
    elif field == "missing":
        del p["hidden"]
    elif field == "float":
        p["seq"] = float(p["seq"])
    elif field == "type":
        p["hidden"] = 1
    elif field == "zero":
        p["request_id"] = 0
    elif field == "status":
        p[field] = "Type to search"
    elif field == "query":
        p[field] = "FORGED"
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
