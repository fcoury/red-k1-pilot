"""Corrupt just the registered split shortcuts or a confirmed target direction."""

from pathlib import Path
import json
import subprocess
import sys

root = Path(__file__).resolve().parent
spec = json.loads((root / ".control").read_bytes())
name = spec["name"]


def read(stream):
    head = stream.readline()
    if not head:
        return None
    length = int(head.split(b":")[1])
    assert stream.readline() == b"\r\n"
    return json.loads(stream.read(length))


def send(stream, msg):
    payload = json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode()
    stream.write(f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload)
    stream.flush()


def alter(reply):
    if "project_open" in reply and name.startswith("to-"):
        reply["project_open"]["direction"] = name[3:]
    if reply.get("method") != "OpenPicker" or not name.startswith("bindings-"):
        return
    params = reply["params"]
    if name == "bindings-injected":
        params["actions"] = spec["bindings"]
        return
    actions = params["actions"]
    if name == "bindings-reversed":
        actions.reverse()
    if name == "bindings-missing":
        del params["actions"]
    if name == "bindings-empty":
        actions.clear()
    if name == "bindings-duplicate":
        actions[1] = actions[0]
    if name == "bindings-key":
        actions[1]["key"] = "Ctrl-s"
    if name == "bindings-label":
        actions[0]["label"] = "Untrusted"
    if name == "bindings-name":
        actions[0]["action"] = "export"
    if name == "bindings-extra":
        actions[0]["item"] = {}
    if name == "bindings-third":
        actions.append(dict(action="export", key="Ctrl-q", label="Export results"))


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            send(vm.stdin, req)
            reply = read(vm.stdout)
            if not reply:
                break
            alter(reply)
            send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
