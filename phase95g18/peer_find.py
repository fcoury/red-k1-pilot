"""Run the real worker. Hold a specific turn or corrupt just its response."""

import json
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


def alter(stage, reply):
    if not scenario.startswith(stage + "-"):
        return
    change = scenario[len(stage) + 1 :]
    fields = reply.get("params", {})
    if change in ("hold", "cancel", "replace", "resize", "timeout"):
        if (root / ".waiting").exists():
            return
        (root / ".waiting").touch()
        until = time.monotonic() + 7
        while not (root / ".continue").exists():
            if time.monotonic() >= until:
                raise TimeoutError("no release")
            time.sleep(0.005)
    elif change == "crash":
        sys.exit(0)
    elif change == "id":
        reply["id"] += 1
    elif change == "call":
        reply["call"] += 1
    elif change == "method":
        reply["method"] = "OpenLocation"
    elif change == "effects":
        reply["effects"] = [["Print", "FORGED"]]
    elif change == "row":
        fields["items"] = [{"id": "row", "label": "FORGED"}]
    elif change == "handle":
        fields["handle"] += 1
    elif change == "key":
        fields["request_id"] += 1
    elif change == "extra":
        fields["path"] = "../blocked"
    elif change == "seq":
        fields["seq"] -= 1
    elif change == "query":
        fields["query"] = "FORGED"
    elif change == "status":
        fields["status"] = "FORGED"
    elif change == "count":
        fields["count"] += 1
    elif change == "timer":
        fields["timer_id"] = "wrong"
    elif change == "delay":
        fields["delay_ms"] = 0
    elif change == "literal":
        fields["regex"] = False
    elif change == "preview":
        fields["preview"] = False
    else:
        raise ValueError(change)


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
