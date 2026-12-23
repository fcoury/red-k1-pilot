"""Capture the original Red terminal with a disposable stdio language server."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import re
import secrets
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g6"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g5")]
from cases_p import PLUGIN, DOC, SPIN, public, variants
from reference_v import (
    STORE,
    PROFILES,
    guards,
    red,
    encode,
    digest,
    compare,
    receipts,
    launch,
    start,
    send,
    keys,
    wait,
    rows,
    end,
    command,
    invoke,
    ANSI,
)


def protected():
    paths = [
        HERE / p for p in ("reference_p.py", "server.py", "cases_p.py", "contract.md", "abi.md")
    ]
    paths += [
        PLUGIN,
        PLUGIN.parent / "fidget/tests/editor.lua",
        ROOT / "phase95g5/reference_v.py",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/editor/rendering.rs",
        ROOT / "reference/src/lsp/types.rs",
        ROOT / "reference/src/lsp/client.rs",
        ROOT / "reference/src/plugin/runtime.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def install(root, c, worker, mutant=False):
    (root / "sample.rs").write_text(DOC)
    server = root / "fixture"
    server.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "server.py").read_text())
    server.chmod(0o700)
    settings = "wrap = false"
    if c["light"]:
        settings += '\ntheme = "red-light.json"'
    source = PLUGIN.read_bytes()
    if mutant:
        source = source.replace(b"item.title = title", b'item.title = "lost"').replace(
            b"title = title,", b'title = "lost",'
        )
    if worker:
        (root / PLUGIN.name).write_bytes(source)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            PLUGIN.name,
            "--grant-progress",
            "fidget",
            "--lsp",
            str(server),
        ]
    else:
        dest = root / "red/plugins/trial.lua"
        dest.parent.mkdir(parents=True)
        dest.write_bytes(source)
        settings += '\n[plugins]\ntrial="trial.lua"'
        args = []
    return settings, server, args


def deliver(root, i, *items):
    pending = root / "pending"
    pending.write_bytes(encode(items))
    pending.replace(root / f"step-{i}")


def ready(root, run, worker):
    start(run)
    wait(run, lambda s: (root / "answer").is_file() and (not worker or "Loaded fidget" in s[-1]))
    cap = json.loads((root / "negotiated").read_bytes())
    answer = json.loads((root / "answer").read_bytes())
    if cap.get("workDoneProgress") is not True or answer != {
        "jsonrpc": "2.0",
        "id": 101,
        "result": None,
    }:
        raise ValueError("missing progress negotiation or wrong creation response")


@contextmanager
def opened(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, server, args = install(root, c, worker, mutant)
        with launch(
            exe, root, [*args, "sample.rs"], settings=cfg, server=None if worker else server
        ) as run:
            ready(root, run, worker)
            yield root, run
            end(run)
        if (root / "sample.rs").read_bytes() != DOC.encode():
            raise ValueError("implicit write")


def observe(raw):
    overlay = []
    for y, line in enumerate(raw[3:-2], 3):
        visible = ANSI.sub("", line).rstrip()
        if not visible:
            continue
        fg = None
        bold = False
        for i, part in enumerate(ANSI.split(line)):
            if not i % 2:
                if part.strip():
                    break
                continue
            ops = part.replace(":", ";").split(";")
            while ops:
                op = ops.pop(0)
                if op in ("", "0"):
                    fg = None
                    bold = False
                if op == "1":
                    bold = True
                if op == "22":
                    bold = False
                if op == "39":
                    fg = None
                if op in ("38", "48") and ops:
                    n = 3 if ops.pop(0) == "2" else 1
                    if op == "38":
                        fg = ";".join(ops[:n])
                    del ops[:n]
        overlay.append([y, re.sub("[" + SPIN + "]", "⠋", visible), fg, bold])
    bar = ANSI.sub("", raw[-2]).strip()
    return dict(
        overlay=overlay,
        mode=bar.split()[0],
        position=bar.split()[-1],
        dirty="[+]" in bar,
        error="failed" in ANSI.sub("", raw[-1]).lower(),
    )


def record(exe, c, worker=None, mutant=False):
    screens = []
    with opened(exe, c, worker, mutant) as (root, run):
        index = 0
        for i, step in enumerate(c["steps"]):
            if "resize" in step:
                width, height = step["resize"]
                run("resize-window", "-t", "pilot", "-x", str(width), "-y", str(height))
                wait(run, lambda s: len(s) == height and len(s[-3].rstrip()) == width - 1)
            else:
                deliver(root, index, step["params"])
                index += 1
                signal = step["signal"] if not mutant or i else "lost"
                wait(run, lambda s: any(signal in row for row in s[3:-2]))
            screens.append(observe(rows(run, True)))
    return dict(name=c["name"], screens=screens)


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(rows):
    for key, value in [
        ("overlay", []),
        ("error", True),
        ("position", "wrong"),
        ("dirty", True),
        ("mode", "wrong"),
    ]:
        first, *tail = rows[0]["screens"]
        yield [dict(rows[0], screens=[dict(first, **{key: value}), *tail]), *rows[1:]]
    yield rows[:-1]
    yield rows[::-1]
    yield [dict(rows[0], screens=rows[0]["screens"][::-1]), *rows[1:]]
    yield [dict(rows[0], screens=rows[0]["screens"][:-1]), *rows[1:]]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="progress-"))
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
                if not first[0]["screens"][0]["overlay"] or encode(changed) == encode(first[0]):
                    raise ValueError("missed broken progress title")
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
