"""Control one real worker's timing and inject malformed frames in a disposable home."""

import json
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).resolve().parent
spec = json.loads((root / "control").read_bytes())
scenario = spec["scenario"]
index = 0


def receive(stream):
    line = stream.readline()
    if not line:
        return None
    size = int(line.split(b":")[1])
    assert stream.readline() == b"\r\n"
    return json.loads(stream.read(size))


def send(stream, msg):
    data = json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode()
    stream.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    stream.flush()


def alter(msg):
    params = msg["params"]
    first = params["items"][0]
    if scenario == "die":
        sys.exit(0)
    if scenario in ["wait", "timeout"]:
        (root / "waiting").touch()
        until = time.monotonic() + 6
        while not (root / "release").exists():
            if time.monotonic() > until:
                sys.exit(0)
            time.sleep(0.004)
    if scenario == "wrong-id":
        msg["id"] += 1
    if scenario == "wrong-call":
        msg["call"] += 1
    if scenario == "method":
        msg["method"] = "OpenPicker"
    if scenario == "handle":
        params["handle"] += 1
    if scenario == "offset":
        params["offset"] = 0
    if scenario == "timer":
        params["timer_id"] = "s-1-100"
    if scenario == "next":
        params["next_timer_id"] = "s-1-1"
    if scenario == "early-end":
        params.pop("next_timer_id", None)
    if scenario == "late-end":
        params["next_timer_id"] = "s-1-4"
    if scenario == "status":
        params["status"] = "Done"
    if scenario == "count":
        params["items"].pop()
    if scenario == "control":
        first["label"] = "\x1b[H"
    if scenario == "uri":
        first["preview"]["path"] = "wrong.rs"
    if scenario == "coordinate":
        first["preview"]["line"] = 0
    if scenario == "key":
        first["id"] = "substitute"
    if scenario == "label":
        first["label"] = "substitute"
    if scenario == "detail":
        first["detail"] = "1:1"
    if scenario == "parent":
        first["symbol"]["parent_id"] = "other"
    if scenario == "icon":
        first["symbol"]["icon"] = "X"
    if scenario == "extra":
        params["owner"] = "other"
    if scenario == "oversized":
        first["label"] = "x" * (512 * 1024)


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while request := receive(sys.stdin.buffer):
            send(vm.stdin, request)
            reply = receive(vm.stdout)
            if reply is None:
                break
            if reply.get("method") == "UpdatePickerItems":
                index += 1
                if index == spec["index"]:
                    alter(reply)
                with (root / "trace").open("a") as log:
                    p = reply["params"]
                    log.write(json.dumps([p["offset"], len(p["items"]), p["status"]]) + "\n")
            if reply.get("method") == "OpenLocation":
                (root / "target").write_text(json.dumps(reply["params"]))
            send(sys.stdout.buffer, reply)
            if scenario == "duplicate" and index == spec["index"]:
                send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
