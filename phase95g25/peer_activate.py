"""Run the real worker. Hold or corrupt an activation reply in a temporary fixture."""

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


def alter(reply):
    if scenario == "hold":
        hold()
        return
    if not scenario.startswith("bad-"):
        return
    field = scenario[4:]
    p = reply["project_panel_open"]
    location = p["location"]
    if field == "id":
        reply["id"] += 1
    elif field in ("handle", "turn", "index"):
        p[field] += 1
    elif field == "row":
        p["row_id"] += "changed"
    elif field in ("line", "column"):
        location[field] += 1
    elif field == "encoding":
        location["column_encoding"] = "utf16"
    elif field == "path":
        location["path"] += "/../other"
    elif field == "float":
        p["index"] = float(p["index"])
    elif field == "fraction":
        location["column"] = 1.5
    elif field == "negative":
        location["line"] = -1
    elif field == "bool":
        p["turn"] = True
    elif field == "nested":
        reply.update(call=1, method="OpenLocation", params=location)
    elif field == "effect":
        reply["effects"] = [["Print", "FORGED"]]
    elif field == "missing":
        del p["location"]
    elif field == "direction":
        p["direction"] = "vertical"
    elif field == "extra":
        p["history_query"] = "FORGED"
    elif field == "foreign":
        reply["project_open"] = p
    elif field == "inner":
        location["unknown"] = True
    elif field == "none":
        reply.pop("project_panel_open")
    elif field == "crash":
        sys.exit(0)
    elif field == "orphan":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
            time.sleep(0.005)
        time.sleep(0.08)
    else:
        raise ValueError(field)


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            with (root / ".trace").open("a") as f:
                f.write(json.dumps([time.monotonic(), req]) + "\n")
            send(vm.stdin, req)
            reply = read(vm.stdout)
            if reply is None:
                break
            if req.get("op") == "project_panel_activate":
                alter(reply)
            if scenario == "injected" and req.get("op") == "project_panel_close":
                reply["project_panel_open"] = {}
            send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
