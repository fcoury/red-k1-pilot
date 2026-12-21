"""Drive complete Red and K1 frames in isolated, offline processes."""

import hashlib
from io import BytesIO
from itertools import groupby
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib

from build import REF, WORK

WORD = struct.Struct("<I")
HEADER = struct.Struct("<14I")
CELL = struct.Struct("<4I")
NONE = 0xFFFFFFFF
VERTICAL, HORIZONTAL, FOCUS = range(0x110000, 0x110003)
RESIZE = 0x200000
MAX_PAYLOAD = 4 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def resize(w, h):
    return RESIZE + 256 * w + h


def keys(sequence):
    return [ord(k) if isinstance(k, str) else k for k in sequence]


def start(w, h, model, text):
    data = text.encode()
    return CELL.pack(w, h, model, len(data)) + data


def pack(cases):
    data = bytearray(WORD.pack(len(cases)))
    for _, w, h, model, text, events in cases:
        data += start(w, h, model, text)
        for event in keys(events):
            data += WORD.pack(event)
        data += WORD.pack(0)
    return bytes(data)


def invoke(binary, data, valid=True):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "red").mkdir()
        plugins = sorted(tomllib.loads((REF / "default_config.toml").read_text())["plugins"])
        (root / "red/config.toml").write_text(f"""splash = false
show_whats_new = false
wrap = false
scrolloff = 3
fetch_release_notes = false
disable_ai = true
disabled_plugins = {json.dumps(plugins)}
[key_hints]
enabled = false
[statusline]
left = ["mode", "filename"]
right = ["position"]
[statusline.icons]
style = "none"
[clipboard]
enabled = false
[updates]
mode = "off"
[lsp]
enabled = false
[formatting]
on_save = false
[completion]
auto_trigger = false
""")
        env = dict(
            HOME=d,
            TMPDIR=d,
            XDG_CONFIG_HOME=d,
            XDG_CACHE_HOME=d,
            TERM="xterm-256color",
            LANG="en_US.UTF-8",
            PATH="/usr/bin:/bin",
            TZ="UTC",
            USER="pilot",
            UBSAN_OPTIONS="halt_on_error=1",
        )
        (root / "input").write_bytes(data)
        with (root / "input").open("rb") as inp, (root / "output").open("wb") as out:
            p = subprocess.run(
                [binary],
                cwd=root,
                env=env,
                stdin=inp,
                stdout=out,
                stderr=subprocess.PIPE,
                timeout=90,
            )
        if (
            (p.returncode == 0) != valid
            or p.returncode < 0
            or b"Sanitizer" in p.stderr
            or b"runtime error:" in p.stderr
        ):
            raise ValueError(f"{binary.name} exited {p.returncode}: {p.stderr[-450:]!r}")
        return (root / "output").read_bytes()


def read_frame(reader):
    prefix = reader.read(4)
    if len(prefix) != 4:
        raise ValueError("missing frame")
    length = WORD.unpack(prefix)[0]
    if not HEADER.size <= length <= MAX_PAYLOAD:
        raise ValueError(f"invalid frame length {length}")
    body = reader.read(length)
    if len(body) != length:
        raise ValueError("short frame")
    return body


def header(body):
    return HEADER.unpack_from(body)[:12]


def cells(body):
    w, h, *_ = header(body)
    offset = HEADER.size
    rows = []
    for _ in range(h):
        row = []
        for _ in range(w):
            fg, bg, mask, n = CELL.unpack_from(body, offset)
            offset += CELL.size
            if (
                fg != NONE
                and fg > 0xFFFFFF
                or bg != NONE
                and bg > 0xFFFFFF
                or mask > 7
                or n > len(body) - offset
            ):
                raise ValueError("bad cell")
            text = body[offset : offset + n].decode()
            offset += n
            row.append((fg, bg, mask, text))
        rows.append(row)
    if offset != len(body):
        raise ValueError("extra cell data")
    return rows


def compact(body):
    rows = []
    for row in cells(body):
        spans = []
        for style, group in groupby(row, key=lambda c: c[:3]):
            spans.append([*style, [item[3] for item in group]])
        rows.append(spans)
    return {"header": header(body), "rows": rows}


def replay(program, cases):
    stream = BytesIO(invoke(program, pack(cases)))
    results = []
    for name, w, h, model, text, events in cases:
        frames = []
        for event in [0, *keys(events)]:
            if RESIZE <= event < RESIZE + 65536:
                w, h = (event >> 8) & 255, event & 255
            body = read_frame(stream)
            if header(body)[:2] != (w, h):
                raise ValueError(f"incorrect frame size {name}")
            frames.append(body)
        results.append((name, frames))
    if stream.read(1):
        raise ValueError("unexpected trailing response")
    return results


def normalized(body):
    return body[:48] + body[56:]


def compare(expected, actual):
    if not expected or len(expected) != len(actual):
        raise ValueError("case count")
    names = set()
    for (name, left), (other, right) in zip(expected, actual, strict=True):
        if name != other or name in names or not left or len(left) != len(right):
            raise ValueError(f"bad case or frame count {name}")
        names.add(name)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            if normalized(a) == normalized(b):
                continue
            if header(a) != header(b):
                raise ValueError(f"{name} frame {i} header {header(a)} != {header(b)}")
            for y, (r, s) in enumerate(zip(cells(a), cells(b), strict=True)):
                for x, (p, q) in enumerate(zip(r, s, strict=True)):
                    if p != q:
                        raise ValueError(f"{name} frame {i} cell ({x},{y}) {p} != {q}")
            raise ValueError("frame encoding mismatch")


def witnesses(results):
    data = dict(results)

    def row(name, i, y):
        return "".join(c[3] for c in cells(data[name][i])[y])

    def expect(ok, label):
        if not ok:
            raise ValueError(f"lost witness: {label}")

    first = data["first"][0]
    expect(header(first) == (80, 24, 1, 0, 0, 0, 80, 22, 0, 0, 4, 0), "first view")
    expect(cells(first)[0][4] == (0x101014, 0xE5484D, 0, "a"), "cursor style")
    expect(row("typing", 4, 0).startswith("  1 a👋 漢 end"), "wide cells")
    expect("INSERT" in row("typing", 4, -2) and "[+]" in row("typing", 4, -2), "dirty insert")
    expect(row("error", 3, -1).strip() == "invalid operator motion", "command error")
    expect(row("count", 3, -1).strip() == "d2", "operator")
    expect(header(data["scroll"][9])[8:] == (3, 0, 5, 6), "top")
    expect(header(data["clip"][1])[8:] == (0, 56, 47, 0), "left")
    expect(header(data["wrap"][1])[10:] == (13, 2), "wrapped cursor")
    expect(header(data["vertical"][2])[2:8] == (2, 1, 40, 0, 40, 22), "right window")
    expect(
        row("shared", 4, 0).count("Zalpha") == 2 and row("shared", 4, 0)[40] == "│", "shared buffer"
    )
    expect(row("horizontal", 1, 11) == "─" * 81, "horizontal")
    expect(cells(data["helix"][2])[0][4][1] == 0x63636B, "selection")


def commitments(cases, rows):
    records = []
    for case, (name, frames) in zip(cases, rows, strict=True):
        if name != case[0] or len(frames) != len(case[-1]) + 1:
            raise ValueError("bad trace identity")
        digest = hashlib.sha256()
        count = 0
        for f in frames:
            w, h = header(f)[:2]
            digest.update(WORD.pack(len(f)))
            digest.update(normalized(f))
            count += w * h
        records.append(
            {
                "id": name,
                "input": sha(pack([case])),
                "frames": len(frames),
                "cells": count,
                "output": digest.hexdigest(),
            }
        )
    return records


def challenge(rows):
    results = {}

    def reject(label, bad):
        try:
            compare(rows, bad)
        except ValueError:
            results[label] = "rejected"
        else:
            raise ValueError(f"accepted broken {label}")

    def flip(index, frame, offset):
        modified = list(rows)
        name, values = modified[index]
        copy = list(values)
        body = bytearray(copy[frame])
        body[offset] ^= 1
        copy[frame] = bytes(body)
        modified[index] = (name, copy)
        return modified

    for label, offset in [
        ("window", 12),
        ("top", 32),
        ("left", 36),
        ("cursor", 40),
        ("foreground", 56),
        ("background", 60),
        ("bold", 64),
        ("glyph", 72),
    ]:
        reject(label, flip(0, 0, offset))
    i = next(i for i, (name, _) in enumerate(rows) if name == "error")
    error = rows[i][1][-1]
    # This command row is all ASCII. Earlier status separators are multibyte.
    offset = len(error) - header(error)[0] * (CELL.size + 1) + CELL.size
    if error[offset : offset + 1] != b"i":
        raise ValueError("expected the first glyph of invalid operator motion")
    reject("wrong error", flip(i, -1, offset))
    reject("missing case", rows[:-1])
    reject("order", rows[::-1])
    reject("duplicate", [rows[0], *rows[:-1]])
    name, values = rows[0]
    reject("missing frame", [(name, values[:-1]), *rows[1:]])
    reject("swapped frames", [(name, [values[1], values[0], *values[2:]]), *rows[1:]])
    compare(rows, flip(0, 0, 48))
    results["duration"] = "accepted"
    return results
