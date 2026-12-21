"""Speak Red v5 to a real, unmodified detached CLI. No desktop clipboard access."""

import contextlib
import json
import socket
import subprocess
import time

from cases import ENTER, ESC, LIMIT, chunk, encode, key


@contextlib.contextmanager
def connection(proc, root):
    run = root / "red/run"
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"owner exited {proc.returncode}: {proc.stderr.read().decode()}")
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(15)
            try:
                token = (run / "pilot.token").read_text().strip()
                if not token:
                    continue
                sock.connect(str(run / "pilot.sock"))
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(0.02)
                continue
            with sock.makefile("rb") as stream:
                sock.sendall(
                    encode(
                        dict(
                            type="connect",
                            protocol_version=5,
                            reconnect_token=token,
                            last_revision=None,
                            columns=80,
                            rows=24,
                            focused=True,
                        )
                    )
                    + b"\n"
                )
                ack = json.loads(stream.readline())
                if ack["type"] == "error" and "already has an attached client" in ack["message"]:
                    time.sleep(0.01)
                    continue
                if ack["type"] != "connected" or ack["protocol_version"] != 5:
                    raise ValueError(ack)
                yield sock, stream, ack
                return
    raise TimeoutError("no authenticated session")


def request(sock, stream, sequence, event):
    sock.sendall(encode(dict(type="input", sequence=sequence, event=event)) + b"\n")
    effects = []
    while True:
        line = stream.readline()
        if not line:
            return {"sequence": sequence, "effects": effects, "closed": True}
        reply = json.loads(line)
        if reply["type"] == "clipboard_write":
            effects.append(reply)
            continue
        if reply["type"] != "render" or reply["sequence"] != sequence:
            raise ValueError(f"unexpected response to {sequence}: {reply}")
        return {"sequence": sequence, "effects": effects, "render": reply["delta"]}


def exercise(proc, root, case):
    rows = []
    with connection(proc, root) as (sock, stream, ack):
        rows.append(ack)
        if case == "clipboard":
            rows.append(request(sock, stream, 1, key("y")))
            rows.append(request(sock, stream, 2, key("y")))
        else:
            rows.append(request(sock, stream, 1, key("i")))
            rows.append(request(sock, stream, 2, {"kind": "paste", "text": "kept "}))
            if case == "overflow":
                for n in range(16):
                    rows.append(request(sock, stream, 3 + n, chunk("x" * (LIMIT // 16))))
                rows.append(request(sock, stream, 19, chunk("!")))
            else:
                rows.append(request(sock, stream, 3, chunk("discard ")))
                if case != "drop":
                    payload = {
                        "malformed": b"{invalid}\n",
                        "truncated": b'{"type":"input"',
                        "oversize": b" " * (2 * 1024 * 1024) + b"\n",
                    }[case]
                    sock.sendall(payload)
                    if case == "truncated":
                        sock.shutdown(socket.SHUT_WR)
                    rows.append({"closed": stream.readline() == b""})

    with connection(proc, root) as (sock, stream, ack):
        rows.append(ack)
        if case != "clipboard":
            for seq, event in enumerate([chunk("fresh ", True), ESC, key(":"), key("w"), ENTER], 1):
                rows.append(request(sock, stream, seq, event))
        else:
            rows.append(request(sock, stream, 1, key("l")))
        sock.sendall(b'{"type":"stop"}\n')
        rows.append(json.loads(stream.readline()))
    return rows


def run(binary, root, env, case):
    with subprocess.Popen(
        [binary, "--core-session", "pilot", "fixture.txt"],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    ) as proc:
        try:
            rows = exercise(proc, root, case)
            status = proc.wait(timeout=15)
            if status:
                raise RuntimeError(proc.stderr.read().decode())
            if case != "clipboard":
                # The save confirmation alone echoes the randomized absolute path.
                # Match the exact text and styled span before making it portable.
                message = f'✓ "{root}/fixture.txt" 1L, 15B written'
                (line,) = (r for r in rows[-2]["render"]["lines"] if r["row"] == 23)
                if line["text"] != message.ljust(80) or line["spans"][0]["text"] != message:
                    raise ValueError(f"unexpected save confirmation: {line['text']!r}")
                for part in (line, line["spans"][0]):
                    part["text"] = part["text"].replace(str(root), "<ROOT>", 1)
            return {"steps": rows, "exit": status}
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
