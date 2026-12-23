"""Record or tamper with real bar action replies inside the temporary test project."""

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
        time.sleep(0.005)


def change(msg):
    if "breadcrumb_jump" not in msg:
        active = msg.get("breadcrumb_bar") or {}
        sibling = msg.get("sibling_bar") or {}
        for bar in (active, sibling):
            for item in bar.get("segments", []):
                if item["id"].endswith(":Pen"):
                    if name == "swap-id":
                        item["id"] = "symbol:root:1:task"
                    if name == "swap-label":
                        item["text"] = item["text"].replace("Pen", "Box")
                    if name == "swap-duplicate":
                        item["id"] = "symbol:root:1:Pen"
        if name == "unsolicited" and sibling:
            msg["breadcrumb_jump"] = dict(
                path="lib/scale.rs", line=1, column=11, column_encoding="utf-16"
            )
        return
    (root / "seen").touch()
    target = msg["breadcrumb_jump"]
    if name.startswith("hold-"):
        hold()
    if name == "wrong-id":
        msg["id"] += 1
    if name == "foreign":
        target["path"] = "src/paint.rs"
    if name == "alias":
        target["path"] = "./lib/scale.rs"
    if name == "outside-path":
        target["path"] = "../outside.rs"
    if name == "uri":
        target["path"] = (root / "lib/scale.rs").as_uri()
    if name == "direction":
        target["direction"] = "right"
    if name == "split-request":
        msg["direction"] = "right"
    if name == "column":
        target["column"] += 1
    if name == "line":
        target["line"] += 1
    if name == "wrong-symbol":
        target.update(line=0, column=4)
    if name == "wrong-type":
        target["column"] = "11"
    if name == "negative":
        target["line"] = -1
    if name == "overflow":
        target["column"] = 2**60
    if name == "bytes":
        target["column_encoding"] = "utf-8"
    if name == "no-encoding":
        del target["column_encoding"]
    if name == "effects":
        msg["effects"] = [["Print", "FORGED"]]
    if name == "ordinary":
        msg["breadcrumb_bar"] = None
    if name == "call":
        value = msg.pop("breadcrumb_jump")
        msg.update(call=1, method="OpenLocation", params=dict(location=value))
        del msg["effects"]
    if name == "missing":
        del msg["breadcrumb_jump"]
    if name == "declined":
        msg["breadcrumb_jump"] = None
    if name == "crash":
        sys.exit(0)
    if name == "orphan":
        parent = os.getpid()
        if os.fork():
            os._exit(0)
        while os.getppid() == parent:
            time.sleep(0.004)
        time.sleep(0.08)


with subprocess.Popen([spec["worker"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as vm:
    try:
        while req := read(sys.stdin.buffer):
            with (root / "trace").open("a") as f:
                f.write(json.dumps(req) + "\n")
            send(vm.stdin, req)
            reply = read(vm.stdout)
            if reply is None:
                break
            if (
                name in ("swap-duplicate", "swap-id")
                and req.get("name") == "window_bar:action:barbecue"
            ):
                reply = dict(
                    id=req["id"],
                    effects=[],
                    breadcrumb_jump=dict(
                        path="lib/scale.rs", line=8, column=3, column_encoding="utf-16"
                    ),
                )
            change(reply)
            send(sys.stdout.buffer, reply)
    finally:
        vm.stdin.close()
        vm.stdout.close()
