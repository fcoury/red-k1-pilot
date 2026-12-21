"""Binary records avoid losing CR, NUL, combining sequences or error identity."""

import json
from pathlib import Path
import struct
import subprocess
import tempfile
import time
from build import WORK, sha
from cases import visible

MAX = 0xFFFFFFFF


def words(items):
    return struct.pack(f"<{len(items)}I", *items)


def pack(cases):
    result = bytearray(words([len(cases)]))
    for _, op, text, args in cases:
        data = text.encode()
        result.extend(words([op, len(data)]))
        result.extend(data)
        result.extend(words([len(args), *args]))
    return bytes(result)


def invoke(binary, payload, valid=True):
    # File-backed streams keep even the largest replies independent of pipe size.
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "input").write_bytes(payload)
        with (root / "input").open("rb") as inp, (root / "output").open("wb") as out:
            start = time.monotonic()
            r = subprocess.run(
                [binary],
                cwd=root,
                stdin=inp,
                stdout=out,
                stderr=subprocess.PIPE,
                timeout=30,
                env={
                    "HOME": d,
                    "TMPDIR": d,
                    "PATH": "/usr/bin:/bin",
                    "UBSAN_OPTIONS": "halt_on_error=1",
                },
            )
            elapsed = round(time.monotonic() - start, 4)
        if (
            (r.returncode == 0) != valid
            or r.returncode < 0
            or b"Sanitizer" in r.stderr
            or b"runtime error:" in r.stderr
        ):
            raise RuntimeError(f"unexpected exit {r.returncode}, stderr: {r.stderr[-500:]!r}")
        return (root / "output").read_bytes(), elapsed


def replay(binary, cases):
    data, elapsed = invoke(binary, pack(cases))
    if len(data) < 4 or len(data) % 4:
        raise ValueError("invalid word stream")
    (count,) = struct.unpack_from("<I", data)
    if count != len(cases):
        raise ValueError(f"expected {len(cases)} records, received {count}")
    offset = 4
    results = []
    for name, op, _, args in cases:
        if offset + 4 > len(data):
            raise ValueError(f"missing result {name}")
        (length,) = struct.unpack_from("<I", data, offset)
        offset += 4
        if op == 5 and length != 1 + 3 * len(args):
            raise ValueError(f"incomplete timing record {name}")
        if 4 * length > len(data) - offset:
            raise ValueError(f"short result {name}")
        vals = list(struct.unpack_from(f"<{length}I", data, offset))
        results.append((name, op, vals))
        offset += length * 4
    if offset != len(data):
        raise ValueError("trailing response")
    return results, elapsed


def canonical(rows):
    for name, op, values in rows:
        if op == 5 and len(values) % 3 != 1:
            raise ValueError(f"missing elapsed word or result in {name}")
    return [(name, op, values[1:] if op == 5 else values) for name, op, values in rows]


def compare(expected, actual):
    if len(expected) != len(actual):
        raise ValueError("record count changed")
    seen = set()
    for (name, op, lhs), (ident, kind, rhs) in zip(canonical(expected), canonical(actual)):
        if name != ident or op != kind or ident in seen:
            raise ValueError(f"case identity mismatch at {name}")
        seen.add(ident)
        if lhs != rhs:
            pos = next(
                (i for i, p in enumerate(zip(lhs, rhs)) if p[0] != p[1]), min(len(lhs), len(rhs))
            )
            raise ValueError(f"{name} word {pos}: {lhs[pos:pos+3]} != {rhs[pos:pos+3]}")


def manifest(cases, rows):
    return [
        {
            "id": name,
            "op": op,
            "input": sha(pack([case])),
            "words": len(vals),
            "expected": sha(words(vals)),
        }
        for case, (name, op, vals) in zip(cases, canonical(rows), strict=True)
    ]


def challenge(rows):
    def injected(kind):
        changed = [(n, op, vs.copy()) for n, op, vs in rows]
        if kind == "value":
            changed[0][2][0] += 1
        if kind == "error":
            vs = next(v for _, op, v in changed if op == 1 and MAX - 3 in v)
            vs[vs.index(MAX - 3)] = MAX - 2
        if kind == "omission":
            changed.pop()
        if kind == "duplicate":
            changed[-1] = changed[0]
        if kind == "order":
            changed[0], changed[1] = changed[1], changed[0]
        if kind == "timing":
            changed[-1][2][0] += 1
        return changed

    verdicts = {}
    for k in ("value", "error", "omission", "duplicate", "order", "timing"):
        try:
            compare(rows, injected(k))
        except ValueError:
            verdicts[k] = "rejected"
        else:
            verdicts[k] = "accepted"
        if (k == "timing") != (verdicts[k] == "accepted"):
            raise AssertionError(k)
    return verdicts


def witnesses(cases, rows):
    # Independent checks for UTF-8 preconditions, UTF-16 surrogate splits,
    # clamping, row partitions and every cursor boundary.
    for (_, _, text, args), (name, op, out) in zip(cases, canonical(rows), strict=True):
        if op in [1, 5]:
            raw = text.encode()
            byte = unit = 0
            scalar = [0]
            lookup = {0: 0}
            for c in text:
                byte += len(c.encode())
                scalar.append(byte)
                if ord(c) > 65535:
                    lookup[unit + 1] = MAX - 3
                unit += 1 + (ord(c) > 65535)
                lookup[unit] = byte
            rev = {byte: i for i, byte in enumerate(scalar)}
            expected = [
                v
                for n in args
                for v in (
                    scalar[min(n, len(text))],
                    rev.get(min(n, len(raw)), MAX - 4),
                    lookup.get(n, MAX - 2),
                )
            ]
            if out != expected:
                raise AssertionError(name)
        if op == 2 and len(out) != 4 * len(args):
            raise AssertionError(name)
        if op == 3 and len(out) != 13 * (len(args) - 2 - args[1]):
            raise AssertionError(name)
        if op == 4:
            offset = 1
            end = 0
            for _ in range(out[0]):
                start, new, br, n = out[offset : offset + 4]
                if start != end or new < start or br > 2:
                    raise AssertionError(name)
                bytes(out[offset + 4 : offset + 4 + n]).decode()
                offset += 4 + n
                end = new
            points = out[offset]
            if args[1] and end + 1 != points:
                raise AssertionError(name)
            if len(out) != offset + 1 + points * 2 + (len(args) - 3) // 2:
                raise AssertionError(name)
    return len(rows)
