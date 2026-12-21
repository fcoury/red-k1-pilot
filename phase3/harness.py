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
REPLY = struct.Struct("<19I")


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


def parse(steps, data, mode=0):
    if len(data) < 4 or WORD.unpack_from(data)[0] != len(steps):
        raise ValueError("wrong step count")
    cursor = 4
    rows = []
    stats = []
    for i, action in enumerate(steps):
        if cursor + REPLY.size > len(data):
            raise ValueError(f"missing response {i}")
        h = REPLY.unpack_from(data, cursor)
        cursor += REPLY.size
        n, m = h[17:]
        if max(n, m, h[5]) > LIMIT or h[0] > 5 or h[3] > 1 or cursor + n + m > len(data):
            raise ValueError(f"bad response {i}")
        if n != (h[5] if mode == 0 or action[0] == 9 else 0):
            raise ValueError(f"incorrect body length {i}")
        if m and action[0] != 5:
            raise ValueError(f"unexpected snapshot {i}")
        rows.append((h[:12], data[cursor : cursor + n], data[cursor + n : cursor + n + m]))
        stats.append((h[12] + (h[13] << 32), *h[14:17]))
        cursor += n + m
    if cursor != len(data):
        raise ValueError("trailing reply")
    return rows, stats


def replay(binary, steps, mode=0):
    return parse(steps, invoke(binary, pack(steps, mode)), mode)


def compare(expected, actual):
    if len(expected) != len(actual):
        raise ValueError("changed action count")
    fields = (
        "status",
        "revision-low",
        "revision-high",
        "dirty",
        "generation",
        "byte-count",
        "scalar-count",
        "line-count",
        "q0",
        "q1",
        "q2",
        "q3",
    )
    for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
        if left[0] != right[0]:
            for key, a, b in zip(fields, left[0], right[0], strict=True):
                if a != b:
                    raise ValueError(f"step {i} {key}: expected {a}, saw {b}")
            raise ValueError(f"step {i} malformed metadata")
        for label, a, b in zip(("document", "snapshot"), left[1:], right[1:], strict=True):
            if a != b:
                at = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                raise ValueError(
                    f"step {i} {label} differs at byte {at} (lengths {len(a)}, {len(b)})"
                )


def commitment(name, steps, rows, mode=0):
    output = hashlib.sha256()
    if len(steps) != len(rows):
        raise ValueError("missing commitment steps")
    for h, text, snapshot in rows:
        output.update(struct.pack("<14I", *h, len(text), len(snapshot)))
        output.update(text)
        output.update(snapshot)
    return {
        "id": name,
        "steps": len(steps),
        "input": sha(pack(steps, mode)),
        "result": output.hexdigest(),
    }


def challenge(binary, visible):
    cases = dict(visible)
    if len(cases) != len(visible):
        raise ValueError("duplicate case IDs")
    verdicts = {}

    def reject(name, key, step, field, value):
        steps = cases[key]
        raw = bytearray(invoke(binary, pack(steps)))
        expected, _ = parse(steps, raw)
        offset = 4
        for _ in range(step):
            h = REPLY.unpack_from(raw, offset)
            offset += REPLY.size + h[17] + h[18]
        meta = REPLY.unpack_from(raw, offset)
        if field == "remove":
            raw = raw[:offset]
        elif field == "body":
            raw[offset + REPLY.size] ^= 1
        elif field == "snapshot":
            raw[offset + REPLY.size + meta[17]] ^= 1
        else:
            WORD.pack_into(raw, offset + 4 * field, value)
        try:
            compare(expected, parse(steps, raw)[0])
        except ValueError:
            verdicts[name] = "rejected"
        else:
            verdicts[name] = "accepted"
        if verdicts[name] != ("accepted" if name in ("timing", "storage") else "rejected"):
            raise AssertionError(name)

    reject("wrong-byte", "D02-restore", 0, "body", 0)
    reject("wrong-error", "D08-invalid", 2, 0, 3)
    reject("stale-position", "D06-pairs", 2, 8, 2)
    reject("stale-snapshot", "D05-snapshot", 5, "snapshot", 0)
    reject("missing-result", "D01-empty", 3, "remove", 0)
    reject("no-op-bumped-revision", "D02-restore", 1, 1, 1)
    reject("wrong-dirty-on-restoration", "D02-restore", 3, 3, 1)
    reject("timing", "D02-restore", 0, 12, 42)
    reject("storage", "D02-restore", 0, 14, 1234)
    return verdicts
