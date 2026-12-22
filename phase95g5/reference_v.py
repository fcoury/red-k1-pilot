"""Collect independent viewport and guide observations with the pinned Red command line."""

import json
from pathlib import Path
import secrets
import time
import re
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
from cases_v import PLUGIN, public, variants

sys.path.insert(0, str(ROOT / "phase95g"))
from verify_g import launch, start, wait, command, end, send, rows

sys.path.insert(0, str(ROOT / "phase95g3"))
from verify_g import keys, invoke

WORK = ROOT / ".work/phase95g5"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ("cases_v.py", "reference_v.py", "abi.md", "contract.md")]
    paths += [
        PLUGIN,
        PLUGIN.parent / "indent_guides/tests/editor.lua",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/editor/rendering.rs",
        ROOT / "reference/src/editor/theme_browser.rs",
        ROOT / "reference/src/plugin/runtime.rs",
        ROOT / "reference/src/plugin/host_api.json",
        ROOT / "reference/themes/red.json",
        ROOT / "reference/themes/red-light.json",
        ROOT / "phase95g/verify_g.py",
        ROOT / "phase95e/verify_e.py",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


ANSI = re.compile(r"\033\[([0-9;:]*)m")


def observe(raw, files):
    fg = None
    bold = False
    guides = []
    lines = []
    for y, row in enumerate(raw):
        text = ""
        for i, part in enumerate(ANSI.split(row)):
            if i % 2:
                fields = part.replace(":", ";").split(";")
                while fields:
                    op = fields.pop(0)
                    if op in ("", "0"):
                        fg = None
                        bold = False
                    if op == "1":
                        bold = True
                    if op == "22":
                        bold = False
                    if op == "39":
                        fg = None
                    if op in ("38", "48") and fields:
                        n = 3 if fields.pop(0) == "2" else 1
                        if op == "38":
                            fg = ";".join(fields[:n])
                        del fields[:n]
            else:
                for ch in part:
                    if ch == "│" and y < len(raw) - 2:
                        guides.append([y, len(text), fg, bold])
                    text += ch
        lines.append(text.rstrip())
    bar = lines[-2]
    file = next(k for k in files if k in bar)
    pos = re.search(r"\d+:\d+$", bar)[0]
    return dict(
        lines=lines[:-2],
        file=file,
        mode=bar.strip().split()[0],
        dirty="[+]" in bar,
        position=pos,
        guides=guides,
        error="failed" in lines[-1].lower(),
    )


def stable(run, files):
    time.sleep(0.115)
    prev = rows(run, True)
    until = time.monotonic() + 4
    while time.monotonic() < until:
        time.sleep(0.03)
        current = rows(run, True)
        if prev == current:
            return observe(current, files)
        prev = current
    raise ValueError("view did not settle")


def prepare(root, c, worker, mutant=False):
    for name, text in c["files"].items():
        (root / name).write_text(text)
    settings = "wrap = " + str(c["wrap"]).lower()
    args = []
    if c["enabled"]:
        source = PLUGIN.read_bytes()
        if mutant:
            source = source.replace(b"priority = 1024,", b"priority = 0,")
        if worker:
            (root / PLUGIN.name).write_bytes(source)
            args = [
                "--plugin-host",
                str(worker),
                "--grant-viewport",
                "indent_guides",
                "--plugin",
                PLUGIN.name,
            ]
        else:
            folder = root / "red/plugins"
            folder.mkdir(parents=True)
            (folder / "trial.lua").write_bytes(source)
            settings += '\n[plugins]\ntrial="trial.lua"'
    return settings, args


def record(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        settings, args = prepare(root, c, worker, mutant)
        with launch(exe, root, [*args, *c["files"]], settings=settings) as run:
            start(run)
            if worker and c["enabled"]:
                wait(run, lambda s: "Loaded indent_guides" in s[-1])
            screens = [stable(run, c["files"])]
            for step in c["steps"]:
                if step.startswith(":"):
                    command(run, step[1:])
                elif step in ("Escape", "Enter", "Backspace"):
                    keys(run, [step])
                else:
                    send(run, step)
                screens.append(stable(run, c["files"]))
            end(run)
        if any((root / n).read_bytes() != body.encode() for n, body in c["files"].items()):
            raise ValueError("disk changed")
        return dict(name=c["name"], screens=screens)


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(rows):
    for key, val in [
        ("guides", []),
        ("position", "99:99"),
        ("error", True),
        ("lines", []),
        ("mode", "wrong"),
        ("file", "b.txt"),
        ("dirty", True),
    ]:
        first, *tail = rows[0]["screens"]
        yield [dict(rows[0], screens=[dict(first, **{key: val}), *tail]), *rows[1:]]
    yield rows[:-1]
    yield list(reversed(rows))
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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="viewport-"))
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
                if not first[0]["screens"][0]["guides"] or encode(changed) == encode(first[0]):
                    raise ValueError("missed broken scope priority")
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
