"""Exercise key streams in isolated, offline editor instances."""

import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib

from build import REF, WORK

WORD = struct.Struct("<I")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pack(cases):
    data = bytearray(WORD.pack(len(cases)))
    for _, model, text, keys in cases:
        body = text.encode()
        data += struct.pack("<II", model, len(body)) + body + WORD.pack(len(keys))
        for k in keys:
            data += WORD.pack(ord(k))
    return bytes(data)


def invoke(binary, data, valid=True):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "red").mkdir()
        plugins = sorted(tomllib.loads((REF / "default_config.toml").read_text())["plugins"])
        (root / "red/config.toml").write_text(f"""splash = false
show_whats_new = false
fetch_release_notes = false
disable_ai = true
disabled_plugins = {json.dumps(plugins)}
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


HEADER = struct.Struct("<20I")
MAX = 2**32 - 1
MODES = ["Normal", "Insert", "Select"]


def stable(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def parse_rust(data, cases):
    responses = iter(data.splitlines())
    traces = []
    for i, (name, _, _, keys) in enumerate(cases):
        states = []
        for j in range(len(keys) + 1):
            n, k, ns, state = json.loads(next(responses))
            if n != i or k != j or ns < 0:
                raise ValueError(f"wrong Rust event order {name} {j}")
            if state["mode"] not in MODES or len(state["ranges"]) > 1:
                raise ValueError(f"unknown state {name} {j}: {state}")
            for reg in ("register", "a"):
                if state[reg] is not None and len(state[reg][1]) != 1:
                    raise ValueError(f"unexpected fragments for {name} {reg} {j}")
            states.append((state, ns))
        traces.append((name, states))
    if next(responses, None) is not None:
        raise ValueError("extra Rust event")
    return traces


def parse_k1(data, cases):
    at = 0

    def take(n):
        nonlocal at
        if n > len(data) - at:
            raise ValueError(f"truncated stream at {at}")
        start = at
        at += n
        return data[start:at]

    def word():
        return WORD.unpack(take(4))[0]

    def register(kind, n):
        if kind > 4 or (kind == 0 and n):
            raise ValueError("bad register")
        return [kind, [take(n).decode()]] if kind else None

    if word() != len(cases):
        raise ValueError("scenario count")
    traces = []
    for name, model, text, keys in cases:
        if word() != len(keys) + 1:
            raise ValueError(f"event count {name}")
        states = []
        for j in range(len(keys) + 1):
            h = HEADER.unpack(take(HEADER.size))
            if (
                h[0] >= len(MODES)
                or max(h[3], h[8], h[9]) > 1
                or h[7] > h[6]
                or ((h[16] == MAX) != (h[17] == MAX))
            ):
                raise ValueError(f"invalid state in {name} at key {j}")
            state = {
                "mode": MODES[h[0]],
                "cursor": [h[1], h[2]],
                "dirty": bool(h[3]),
                "revision": h[4] + (h[5] << 32),
                "nodes": h[6],
                "current": h[7],
                "active": bool(h[8]),
                "pending": bool(h[9]),
                "text": take(h[10]).decode(),
                "register": register(h[11], h[12]),
                "a": register(h[13], h[14]),
                "error": take(h[15]).decode() if h[15] else None,
                "ranges": [] if h[16] == MAX else [[h[16], h[17]]],
            }
            ns = h[18] + (h[19] << 32)
            if j == 0 and ns:
                raise ValueError("nonzero initial timer")
            states.append((state, ns))
        traces.append((name, states))
    if at != len(data):
        raise ValueError("trailing data")
    return traces


def replay(binary, cases, rust=False):
    raw = invoke(binary, pack(cases))
    return (parse_rust if rust else parse_k1)(raw, cases)


def compare(expected, actual):
    if len(expected) != len(actual) or not expected:
        raise ValueError("case count mismatch")
    seen = set()
    for (name, left), (ident, right) in zip(expected, actual, strict=True):
        if name != ident or name in seen or len(left) != len(right) or not left:
            raise ValueError(f"case identity or event count at {name}")
        seen.add(name)
        for i, ((a, _), (b, _)) in enumerate(zip(left, right, strict=True)):
            if a.keys() != b.keys():
                raise ValueError(f"{name} step {i}: different observation keys")
            for key in a:
                if stable(a[key]) != stable(b[key]):
                    raise ValueError(
                        f"{name} step {i} {key}: expected {repr(a[key])[:100]}, got {repr(b[key])[:100]}"
                    )


def commitments(cases, results):
    records = []
    for case, (name, rows) in zip(cases, results, strict=True):
        if name != case[0] or len(rows) != len(case[3]) + 1:
            raise ValueError("response shape")
        records.append(
            {
                "id": name,
                "model": case[1],
                "keys": len(case[3]),
                "input_sha256": sha(pack([case])),
                "states_sha256": sha(stable([s for s, _ in rows])),
            }
        )
    return records


def challenge(rows):
    import copy

    tests = {}

    def replace(name, index, field, value):
        def mutate(changed):
            dict(changed)[name][index][0][field] = value

        return mutate

    def reject(label, fn):
        changed = copy.deepcopy(rows)
        fn(changed)
        try:
            compare(rows, changed)
        except ValueError:
            tests[label] = "rejected"
        else:
            raise AssertionError(f"accepted bad {label}")

    reject("text", replace("vim-journey", 3, "text", "wrong"))
    reject("mode", replace("helix-selection", 1, "mode", "Normal"))
    reject("pending", replace("vim-double-count", 2, "pending", False))
    reject("cursor", replace("vim-journey", 5, "cursor", [3, 0]))
    reject("register", replace("vim-delete-word", 2, "register", None))
    reject("macro", replace("vim-macro-delete", 4, "a", None))
    reject("shape", replace("vim-yank-line", 2, "register", [1, ["one\n"]]))
    reject("selection", replace("helix-selection", 2, "ranges", [[1, 2]]))
    reject("undo", replace("vim-journey", 5, "nodes", 0))
    reject("error", replace("vim-invalid-motion", 3, "error", "wrong"))
    reject("missing-event", lambda a: a[0][1].pop())
    reject("missing-case", lambda a: a.pop())
    reject("duplicate", lambda a: a.__setitem__(1, a[0]))
    reject("order", lambda a: a[0][1].reverse())
    changed = copy.deepcopy(rows)
    changed[0][1][2] = (changed[0][1][2][0], 1001)
    compare(rows, changed)
    tests["elapsed"] = "accepted"
    return tests


def witnesses(rows):
    """Hand-checked public sequences, independent of candidate and golden hashes."""
    data = dict(rows)

    def at(name, step, **expected):
        state = data[name][step][0]
        for k, value in expected.items():
            if state[k] != value:
                raise ValueError(f"{name}/{step}/{k}: {state[k]} != {value}")

    at("vim-journey", 1, mode="Insert", active=True, nodes=0)
    at("vim-journey", 4, text="a👋漢end\n", cursor=[3, 0], revision=3)
    at("vim-journey", 5, mode="Normal", active=False, nodes=1, cursor=[2, 0])
    at("vim-journey", 7, pending=True, text="a👋漢end\n")
    at("vim-journey", 8, register=[1, ["a👋"]], text="漢end\n", nodes=2)
    at("vim-journey", 9, current=1, text="a👋漢end\n")
    at("vim-journey", 10, current=2, text="漢end\n")
    at("vim-double-count", 4, text="five", register=[1, ["one two three four "]])
    at("vim-yank-line", 2, register=[2, ["one\n"]], revision=0)
    at("vim-dot-motion", 3, text="rabbit", register=[1, ["elephant "]])
    at("vim-macro-count", 7, text="def", nodes=2, a=[1, ["x"]])
    at("vim-macro-count", 8, text="bcdef", current=1)
    at("vim-invalid-motion", 3, error="invalid operator motion", text="alpha beta")
    at("helix-selection", 1, mode="Select")
    at("helix-selection", 2, mode="Select", ranges=[[0, 2]])
    at("helix-selection", 3, text="cde\n", register=[3, ["ab"]])
    at("helix-selection", 4, text="abcde\n", ranges=[[0, 2]])
    at("helix-line", 2, text="beta\n", register=[3, ["alpha\n"]])
    at("helix-insert", 4, cursor=[2, 0], mode="Normal", nodes=1)
    at("helix-count-motion", 1, pending=True)
