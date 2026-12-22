"""An isolated worker recording the host's save and shutdown sequence."""

import json
from pathlib import Path
import sys


def send(message):
    data = json.dumps(message).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


def main():
    source = sys.stdin.buffer
    while header := source.readline():
        size = int(header.split(b":")[1])
        if source.readline() != b"\r\n":
            raise ValueError("bad frame")
        req = json.loads(source.read(size))
        op, tag = req["op"], req["id"]
        with Path(__file__).with_name("trace.jsonl").open("a") as output:
            output.write(json.dumps([tag, op, req.get("name")]) + "\n")
        if op == "load":
            send(dict(id=tag, commands=[], events=["file:saved"], before_exit=True))
        elif op == "event":
            send(dict(id=tag, effects=[]))
        elif op == "exit":
            return
        else:
            raise ValueError(op)


if __name__ == "__main__":
    main()
