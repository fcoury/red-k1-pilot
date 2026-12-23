"""Run the real worker. Interpose on one project selection in a temporary fixture."""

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
    if scenario == "hold-" + stage:
        hold()
    if stage != "select":
        return
    action = reply["project_open"]
    location = action["location"]
    if scenario in ("handle", "seq", "request_id", "index"):
        action[scenario] += 1
    elif scenario in ("column", "line"):
        location[scenario] += 1
    elif scenario in ("negative", "float", "huge", "boolean"):
        action["index"] = {"negative": -1, "float": 1.0, "huge": 2**60, "boolean": True}[scenario]
    elif scenario == "command":
        reply["id"] += 1
    elif scenario == "direction":
        action["direction"] = "vertical"
    elif scenario == "no-direction":
        del action["direction"]
    elif scenario == "encoding":
        location["column_encoding"] = "utf-16"
    elif scenario == "relative":
        location["path"] = "lib/blue.txt"
    elif scenario == "alias":
        location["path"] = location["path"].replace("/lib/", "/lib/../lib/")
    elif scenario == "foreign":
        location["path"] = str(root / "src/ink.txt")
    elif scenario == "row-id":
        action["row_id"] += ":0"
    elif scenario == "extra":
        action["other"] = "x"
    elif scenario == "extra-location":
        location["file"] = "../"
    elif scenario == "effect":
        reply["effects"] = [["Print", "FORGED"]]
    elif scenario == "nested":
        del reply["project_open"]
        del reply["effects"]
        reply.update(
            call=4, method="OpenLocation", params=dict(location=location, direction="current")
        )
    elif scenario == "history":
        action["history_query"] = "FORGED"
    elif scenario == "missing":
        del reply["project_open"]
    elif scenario == "no-history":
        del action["history_query"]
    elif scenario == "crash":
        sys.exit(0)
    elif scenario == "orphan":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
            time.sleep(0.004)
        time.sleep(0.06)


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
            if stage:
                alter(stage, reply)
            send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
