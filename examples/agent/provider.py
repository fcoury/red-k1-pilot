#!/usr/bin/python3 -ISB
"""A deterministic local conversation for the Red K1 demo. No model or network."""

import json
import sys
import time


def receive():
    stream = sys.stdin.buffer
    header = stream.readline()
    if not header:
        raise SystemExit(0)
    if not header.startswith(b"Content-Length: ") or stream.readline() != b"\r\n":
        raise ValueError("invalid frame")
    size = int(header.split(b":")[1])
    if not 0 < size <= 4194304:
        raise ValueError("invalid size")
    value = json.loads(stream.read(size))
    if value["op"] == "cancel":
        raise SystemExit(0)
    return value


def send(frame):
    data = json.dumps(frame, ensure_ascii=False, separators=(",", ":")).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


def turn(prompt, number):
    session, current = prompt["session"], prompt["turn"]

    def emit(op, **payload):
        send(dict(op=op, session=session, turn=current, **payload))

    def tool(call, name, **arguments):
        emit("tool", call=call, tool=name, arguments=dict(path="doc.md", **arguments))
        reply = receive()
        if (reply["op"], reply["session"], reply["turn"], reply["call"]) != (
            "result",
            session,
            current,
            call,
        ):
            raise ValueError("unexpected tool response")
        if not reply["ok"]:
            emit("delta", text="Request stopped (" + reply["error"] + ").")
            return None
        return reply["value"]

    def inspect(change):
        page = tool(1, "read_file", start_line=1, line_count=1)
        if not page:
            return
        first = page["content"].rstrip("\r\n")
        if not change:
            emit("delta", text="First line: " + first)
            return
        if "draft" not in first:
            emit("delta", text="No draft marker on line one.")
            return
        column = len(first.split("draft", 1)[0].encode("utf-16-le")) // 2
        edit = dict(
            start=dict(line=0, character=column),
            end=dict(line=0, character=column + 5),
            new_text="ready",
        )
        result = tool(2, "apply_edits", expected_revision=page["revision"], edits=[edit])
        if result:
            emit("delta", text="Saved doc.md" if result["saved"] else "Change not saved")

    emit("accepted")
    text = prompt["text"].strip().lower()
    if text in ("read", "edit"):
        inspect(text == "edit")
    elif text == "slow":
        emit("delta", text="Waiting. Press Escape to stop.")
        receive()  # The editor sends cancel and closes the connection.
        raise ValueError("expected cancellation")
    elif text == "error":
        emit("error", message="Demo failure")
        return
    else:
        emit("delta", text=f"Local turn {number}. ")
        time.sleep(0.14)
        emit("delta", text="Try read, edit or slow.")
    emit("completed")


if __name__ == "__main__":
    number = 0
    while True:
        prompt = receive()
        if prompt["op"] != "prompt":
            raise ValueError("expected prompt")
        number += 1
        turn(prompt, number)
