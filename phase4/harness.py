"""Ordered, exact trace comparison. Keep diagnostics separate from behavioral values."""

import hashlib
from pathlib import Path
import struct
import subprocess
import tempfile
from build import WORK
from cases import LIMIT

WORD = struct.Struct("<I")
REQUEST = struct.Struct("<6I")
REPLY = struct.Struct("<29I")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(steps, mode=0):
    data = bytearray(struct.pack("<II", mode, len(steps)))
    for op, a, b, c, d, text in steps:
        body = text.encode()
        data.extend(REQUEST.pack(op, a, b, c, d, len(body)))
        data.extend(body)
    return bytes(data)


def invoke(binary, data, valid=True):
    # Avoid duplex pipe backpressure and never touch the user's editor state.
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "input").write_bytes(data)
        with (root / "input").open("rb") as stdin, (root / "output").open("wb") as stdout:
            proc = subprocess.run(
                [binary],
                stdin=stdin,
                stdout=stdout,
                stderr=subprocess.PIPE,
                timeout=45,
                cwd=d,
                env={
                    "HOME": d,
                    "TMPDIR": d,
                    "PATH": "/usr/bin:/bin",
                    "UBSAN_OPTIONS": "halt_on_error=1",
                },
            )
        if (
            (proc.returncode == 0) != valid
            or proc.returncode < 0
            or b"Sanitizer" in proc.stderr
            or b"runtime error:" in proc.stderr
        ):
            raise RuntimeError(f"unexpected exit {proc.returncode}: {proc.stderr[-400:]!r}")
        return (root / "output").read_bytes()


TRIPLE = struct.Struct("<3I")
NODE = struct.Struct("<12I")


def parse(steps, data, mode=0):
    if len(data) < 4 or WORD.unpack_from(data)[0] != len(steps):
        raise ValueError("response count")
    offset = 4
    rows = []
    diagnostics = []
    for i, action in enumerate(steps):
        if offset + REPLY.size > len(data):
            raise ValueError(f"missing response {i}")
        h = REPLY.unpack_from(data, offset)
        offset += REPLY.size
        n, m, length = h[23:26]
        full = mode == 0 or action[0] == 14
        if (
            n > len(steps)
            or m != (h[10] if full else 0)
            or m > 512
            or length > LIMIT
            or (length and not full)
        ):
            raise ValueError(f"response shape at {i}")
        end = offset + n * TRIPLE.size
        start_text = end + m * NODE.size
        if start_text + length > len(data):
            raise ValueError(f"short response {i}")
        edits = tuple(TRIPLE.iter_unpack(data[offset:end]))
        nodes = tuple(NODE.iter_unpack(data[end:start_text]))
        offset = start_text + length
        rows.append((h[:23], edits, nodes, data[start_text:offset]))
        diagnostics.append((h[26] + (h[27] << 32), h[28]))
    if offset != len(data):
        raise ValueError("trailing data")
    return rows, diagnostics


def replay(binary, steps, mode=0):
    return parse(steps, invoke(binary, pack(steps, mode)), mode)


def compare(expected, received):
    if len(expected) != len(received):
        raise ValueError("wrong response count")
    for i, (left, right) in enumerate(zip(expected, received, strict=True)):
        for key, a, b in zip(("metadata", "applied", "tree", "text"), left, right, strict=True):
            if a != b:
                at = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                raise ValueError(f"step {i} {key}[{at}]: {a[at:at+1]!r} != {b[at:at+1]!r}")


def commitment(name, steps, rows, mode=0):
    output = hashlib.sha256()
    if len(steps) != len(rows):
        raise ValueError("missing steps")
    for h, edits, nodes, text in rows:
        output.update(struct.pack("<26I", *h, len(edits), len(nodes), len(text)))
        for e in edits:
            output.update(TRIPLE.pack(*e))
        for n in nodes:
            output.update(NODE.pack(*n))
        output.update(text)
    return {
        "id": name,
        "steps": len(steps),
        "input": sha(pack(steps, mode)),
        "result": output.hexdigest(),
    }


def challenge(binary, public):
    cases = dict(public)
    if len(cases) != len(public):
        raise ValueError("duplicate histories")
    results = {}

    def exercise(name, key, condition, field):
        steps = cases[key]
        data = bytearray(invoke(binary, pack(steps)))
        rows, _ = parse(steps, data)
        offset = 4
        for action, (h, edits, nodes, live) in zip(steps, rows, strict=True):
            if condition(action, h, edits, nodes, live):
                break
            offset += REPLY.size + len(edits) * TRIPLE.size + len(nodes) * NODE.size + len(live)
        else:
            raise AssertionError(f"no injection site for {name}")
        if field == "omit":
            data = data[:offset]
        elif field == "reverse":
            p = offset + REPLY.size
            q = p + len(edits) * TRIPLE.size
            data[p:q] = b"".join(TRIPLE.pack(*e) for e in reversed(edits))
        elif field == "text":
            data[offset + REPLY.size + len(edits) * TRIPLE.size + len(nodes) * NODE.size] ^= 1
        elif field == "parent":
            data[offset + REPLY.size + len(edits) * TRIPLE.size] ^= 1
        else:
            data[offset + 4 * field] ^= 1
        try:
            compare(rows, parse(steps, data)[0])
        except ValueError:
            results[name] = "rejected"
        else:
            results[name] = "accepted"
        if results[name] != ("accepted" if name in ("clock", "storage") else "rejected"):
            raise AssertionError(name)

    def is_op(n):
        return lambda a, *_: a[0] == n

    exercise("wrong-text", "T02-insert", is_op(2), "text")
    exercise("wrong-error", "T01-empty", is_op(2), 0)
    exercise("missing", "T03-multi", is_op(4), "omit")
    exercise("cursor", "T03-multi", is_op(4), 6)
    exercise("mark", "T12-marks", is_op(4), 16)
    exercise("selection", "T07-fork", is_op(6), 12)
    exercise("wrong-parent", "T07-fork", is_op(6), "parent")
    exercise("replay-order", "T03-multi", is_op(4), "reverse")
    exercise("empty-commit", "T01-empty", is_op(3), 10)
    exercise("dirty", "T05-restore", is_op(8), 3)
    exercise("recovery", "T10-recovery", is_op(12), 19)
    exercise("clock", "T10-recovery", is_op(12), 26)
    exercise("storage", "T10-recovery", is_op(12), 28)
    return results
