"""Disposable peer for early, partial, mismatched and stalled responses."""

import json
from pathlib import Path
import sys
import time


def send(msg):
    data = json.dumps(msg).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


def main():
    channel = sys.stdin.buffer
    folder = Path(__file__).parent
    while line := channel.readline():
        length = int(line.split(b":")[1])
        assert channel.readline() == b"\r\n"
        msg = json.loads(channel.read(length))
        tag = msg["id"]
        if msg.get("op") == "load":
            name = msg["owner"]
            send(dict(id=tag, commands=[dict(name=name, agent=False, arguments=False)], events=[]))
        elif "response" in msg:
            (folder / "answer").write_text(json.dumps(msg))
            if name == "Stall":
                time.sleep(8)
            send(dict(id=tag, effects=[["Print", "done"]]))
        else:
            request = dict(id=tag, call=1, method="OpenInput", params=dict(title=name, initial=""))
            if name == "Mismatch":
                request["call"] = 2
            send(request)
            if name in ("Early", "Partial", "Closed"):
                deadline = time.monotonic() + 6
                while not (folder / "release").exists() and time.monotonic() < deadline:
                    time.sleep(0.005)
                if name == "Closed":
                    break
                if name == "Partial":
                    sys.stdout.buffer.write(b"Content-Len")
                    sys.stdout.buffer.flush()
                else:
                    send(dict(id=tag, effects=[["Print", "unexpected"]]))


if __name__ == "__main__":
    main()
