"""Disposable local provider for the editor comparison. One control file per temporary home."""

import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent
SOURCE = sys.stdin.buffer
SINK = sys.stdout.buffer


def record(name, data):
    with (ROOT / name).open("ab") as f:
        f.write(json.dumps(data, sort_keys=True, ensure_ascii=False).encode() + b"\n")


def read():
    line = SOURCE.readline()
    if not line:
        raise SystemExit(0)
    assert line.startswith(b"Content-Length: ") and SOURCE.readline() == b"\r\n"
    size = int(line.split(b":")[1])
    assert 0 < size <= 4194304
    frame = json.loads(SOURCE.read(size))
    record("host.jsonl", frame)
    if frame.get("op") == "cancel":
        raise SystemExit(0)
    return frame


def send(msg, fragment=False):
    data = json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode()
    header = f"Content-Length: {len(data)}\r\n\r\n".encode()
    if fragment:
        SINK.write(header[:8])
        SINK.flush()
        time.sleep(0.025)
        SINK.write(header[8:] + data)
    else:
        SINK.write(header + data)
    SINK.flush()


def gate(name):
    (ROOT / (name + ".ready")).touch()
    deadline = time.monotonic() + 18
    while not (ROOT / (name + ".release")).is_file():
        if time.monotonic() > deadline:
            raise SystemExit(2)
        time.sleep(0.01)


def turn(request, number):
    assert set(request) == {"op", "session", "turn", "text"} and request["op"] == "prompt"
    stamp = {k: request[k] for k in ("session", "turn")}
    assert all(type(v) is int and v > 0 for v in stamp.values())

    def emit(op, **values):
        send(dict(stamp, op=op, **values))

    control = json.loads((ROOT / "scenario.json").read_bytes())
    mode = control.get("mode") or request["text"]
    if mode == "drop":
        raise SystemExit(0)
    if mode == "unsolicited":
        emit("delta", text="premature")
        return
    if mode == "broken":
        SINK.write(b"Content-Length: 1\r\n\r\n[")
        SINK.flush()
        return
    if mode == "wrong-turn":
        send(dict(stamp, op="accepted", turn=stamp["turn"] + 1))
        return
    if mode == "wrong-session":
        send(dict(stamp, op="accepted", session=stamp["session"] + 1))
        return
    if mode == "extra":
        emit("accepted", extra="bad")
        return
    if mode == "duplicate":
        raw = b'{"op":"accepted","op":"accepted","session":%d,"turn":%d}' % (
            stamp["session"],
            stamp["turn"],
        )
        SINK.write(f"Content-Length: {len(raw)}\r\n\r\n".encode() + raw)
        SINK.flush()
        return
    send(dict(stamp, op="accepted"), mode == "fragment")
    if mode == "duplicate-accepted":
        emit("accepted")
        return
    if mode == "error":
        emit("error", message="offline")
        return
    if mode == "overflow":
        emit("delta", text="q" * 65537)
        return
    if mode == "bad-call":
        emit("tool", call=2, tool="read_file", arguments={"path": "doc.md"})
        return
    if mode == "idle":
        emit("delta", text="waiting")
        read()
        return
    if mode == "stream":
        emit("delta", text="hello")
        gate("stream")
        emit("delta", text=" snow 雪")
    if mode == "pause":
        gate("pause")
    for n, item in enumerate(control.get("calls", []), 1):
        if item.get("gate"):
            gate(item["gate"])
        if "external" in item:
            (ROOT / "doc.md").write_bytes(item["external"].encode())
        record("requests.jsonl", dict(call=n, tool=item["tool"]))
        emit("tool", call=n, tool=item["tool"], arguments=item["arguments"])
        if mode == "lost" and n == 2:
            # The provider exits but a short-lived child still holds the
            # socket. The editor must discard its pending save authority.
            import subprocess

            helper = subprocess.Popen(["/bin/sleep", "8"])
            record("helper.jsonl", dict(pid=helper.pid))
            return
        if mode == "early":
            emit("completed")
        if mode == "partial":
            SINK.write(b"Content-Le")
            SINK.flush()
        response = read()
        assert response["op"] == "result" and response["call"] == n and type(response["ok"]) is bool
        assert all(response[k] == v for k, v in stamp.items())
        assert set(response) == {
            "op",
            "session",
            "turn",
            "call",
            "ok",
            "value" if response["ok"] else "error",
        }
        if item.get("inspect_disk"):
            record("disk.jsonl", (ROOT / "doc.md").read_bytes().decode())
        record("answers.jsonl", response)
    if mode == "stream":
        pass
    elif mode == "follow":
        emit("delta", text=f"turn {number}")
    else:
        emit("delta", text="done")
    emit("completed")


def main():
    record("launch.jsonl", dict(pid=os.getpid(), cwd=os.getcwd(), env=sorted(os.environ)))
    i = 0
    while True:
        i += 1
        msg = read()
        turn(msg, i)
        if msg.get("text") == "lost":
            return


if __name__ == "__main__":
    main()
