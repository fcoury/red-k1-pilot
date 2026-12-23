"""A deliberately untrusted peer for testing the host's overlay boundary."""

import json
from pathlib import Path
import sys
import time

root = Path(__file__).parent
scenario = (root / "scenario").read_text()
stream = sys.stdin.buffer


def send(value):
    data = json.dumps(value).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


while header := stream.readline():
    assert stream.readline() == b"\r\n"
    request = json.loads(stream.read(int(header.split(b":")[1])))
    key = request["id"]
    if request.get("op") == "load":
        assert ("progress" in request) == (scenario != "forged")
        assert "view" not in request
        send(dict(id=key, commands=[], events=["editor:ready", "cursor:moved"]))
        continue
    entry = dict(text="visible task", fg=0x819ABC, bold=True, italic=False)
    drawing = [entry]
    if request["name"] == "cursor:moved":
        if scenario == "clear":
            drawing = []
        elif scenario == "late":
            (root / "waiting").touch()
            until = time.monotonic() + 2
            while not (root / "release").exists():
                assert time.monotonic() < until
                time.sleep(0.005)
            drawing = [dict(entry, text="stale task")]
        elif scenario == "stale":
            key -= 1
        elif scenario == "rows":
            drawing *= 65
        elif scenario == "bytes":
            drawing += [dict(entry, text="x" * 4096)] * 8
        else:
            change = {
                "control": {"text": "\x1b[2J"},
                "extra": {"owner": "other"},
                "color": {"fg": 0x1000000},
                "bold": {"bold": 1},
                "long": {"text": "z" * 4097},
                "c1": {"text": "\u009b2J"},
            }[scenario]
            drawing.append(dict(entry, **change))
    send(dict(id=key, effects=[["Print", "painted"]], overlay=drawing))
    if scenario == "death":
        until = time.monotonic() + 3
        while not (root / "release").exists():
            assert time.monotonic() < until
            time.sleep(0.01)
        break
