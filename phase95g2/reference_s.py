"""Collect independent search observations with the pinned Red command line."""

import json
from pathlib import Path
import secrets
import re
import time
from concurrent.futures import ThreadPoolExecutor
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "phase95")]
from baseline import (
    STORE,
    PROFILES,
    guards,
    compare,
    receipts,
    digest,
    encode,
    red,
    environment,
)
from cases_s import PLUGIN, public, variants

sys.path.insert(0, str(ROOT / "phase95g"))
from verify_g import launch, start, expect, command, end, keys, send, rows

WORK = ROOT / ".work/phase95g2"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ("cases_s.py", "reference_s.py", "abi.md", "contract.md")]
    paths += [
        PLUGIN,
        PLUGIN.parent / "cool_search/tests/editor.lua",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/editor/rendering.rs",
        ROOT / "reference/src/buffer.rs",
        ROOT / "reference/Cargo.lock",
        ROOT / "phase95g/verify_g.py",
        ROOT / "phase95e/verify_e.py",
        ROOT / "phase95d/verify_d.py",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


ANSI = re.compile(r"\033\[([0-9;:]*)m")
COLORS = {"51;38;42": "m", "90;48;52": "M"}


def frame(raw):
    # Track SGR background through line boundaries. Cursor blocks paint
    # over the match on both hosts. Compare the remaining colored cells.
    bg = None
    lines = []
    for row in raw:
        text = ""
        ink = ""
        for i, part in enumerate(ANSI.split(row)):
            if i % 2 == 0:
                text += part
                ink += COLORS.get(bg, ".") * len(part)
                continue
            fields = part.replace(":", ";").split(";")
            while fields:
                op = fields.pop(0)
                if op in ("", "0", "49"):
                    bg = None
                if op in ("38", "48") and fields:
                    n = 3 if fields.pop(0) == "2" else 1
                    if op == "48":
                        bg = ";".join(fields[:n])
                    del fields[:n]
        lines.append((text, ink))
    status = lines[-2][0].strip()
    mode = status.split()[0]
    active = next(f for f in ("a.txt", "b.txt") if f in status)
    position = re.search(r"\d+:\d+$", status)[0]
    body = []
    for text, ink in lines[:-2]:
        prefix = re.match(r"^ *\d+ ", text)
        if prefix and text[prefix.end() :]:
            body.append((text[prefix.end() :], ink[prefix.end() :]))
    message = lines[-1][0].strip()
    warning = next(
        (
            s
            for s in ("Pattern not found", "no previous search", "invalid search pattern")
            if s in message
        ),
        "",
    )
    return dict(
        active=active,
        mode=mode,
        position=position,
        body=body,
        query=message if mode == "SEARCH" else "",
        error=warning,
        dirty="[+]" in status,
    )


def stable(run):
    # Wait for any asynchronous clear, then require two stable samples.
    time.sleep(0.075)
    last = rows(run, True)
    until = time.monotonic() + 4
    while time.monotonic() < until:
        time.sleep(0.025)
        current = rows(run, True)
        if last == current:
            return frame(current)
        last = current
    raise ValueError("terminal did not settle")


def record(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for file, body in c["files"].items():
            (root / file).write_bytes(body.encode())
        script = PLUGIN.read_bytes()
        if mutant:
            script = script.replace(b"not searches[event.cause]", b"true")
        settings = "wrap = false"
        args = []
        if c["active"]:
            if worker:
                (root / "cool_search.lua").write_bytes(script)
                args = ["--plugin-host", str(worker)]
            else:
                folder = root / "red/plugins"
                folder.mkdir(parents=True)
                (folder / "trial.lua").write_bytes(script)
                settings += '\n[plugins]\ntrial="trial.lua"'
        with launch(exe, root, [*args, *c["files"]], settings=settings) as run:
            start(run)
            if worker and c["active"]:
                expect(run, "plugin-load cool_search.lua", "Loaded cool_search")
            frames = []
            for op in c["steps"]:
                if op.startswith(":"):
                    command(run, op[1:])
                elif op in ("Enter", "Escape", "Backspace", "Up", "Down", "Left", "Right"):
                    keys(run, [op])
                else:
                    send(run, op)
                frames.append(stable(run))
            end(run)
        if any((root / f).read_bytes() != t.encode() for f, t in c["files"].items()):
            raise ValueError("implicit write")
        return dict(name=c["name"], frames=frames)


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(rows):
    for key, val in [
        ("position", "99:99"),
        ("error", "wrong"),
        ("body", []),
        ("mode", "wrong"),
        ("active", "wrong"),
        ("dirty", True),
        ("query", "wrong"),
    ]:
        first, *tail = rows[0]["frames"]
        yield [dict(rows[0], frames=[dict(first, **{key: val}), *tail]), *rows[1:]]
    yield rows[:-1]
    yield list(reversed(rows))
    yield [dict(rows[0], frames=rows[0]["frames"][:-1]), *rows[1:]]


def challenge(rows):
    n = 0
    for bad in faults(rows):
        try:
            compare(rows, bad)
        except ValueError:
            n += 1
        else:
            raise ValueError("fault accepted")
    return n


def hidden(info):
    return list(variants(int.from_bytes((STORE / info["cohort"] / "seed").read_bytes(), "little")))


def fixed():
    d = json.loads(BASE.read_bytes())
    if d["protected"] != protected() or d["trace"] != digest(TRACE.read_bytes()):
        raise RuntimeError("reference drift")
    return d


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("refusing to overwrite frozen input")
    WORK.mkdir(exist_ok=True, parents=True)
    STORE.mkdir(exist_ok=True, parents=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="search-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for p in PROFILES:
            for run in (1, 2):
                try:
                    rows = original(p, cases)
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference failure") from None
                    raise
                print(label, p, run, len(rows), flush=True)
            if label == "public":
                changed = record(red(p), cases[0], mutant=True)
                normal = first[0]["frames"]
                if (
                    encode(changed) == encode(first[0])
                    or not any("m" in ink for _, ink in normal[1]["body"])
                    or any("m" in ink for _, ink in normal[2]["body"])
                ):
                    raise ValueError("comparison missed broken search navigation")
        data[label] = receipts(cases, first)
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
    if protected() != data["protected"]:
        raise RuntimeError("reference drift")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
