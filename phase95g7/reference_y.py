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
WORK = ROOT / ".work/phase95g7"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g5")]
from cases_y import PLUGIN, public, variants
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
        HERE / p for p in ("reference_y.py", "server.py", "cases_y.py", "contract.md", "abi.md")
    ]
    paths += [
        PLUGIN,
        PLUGIN.parent / "lsp_symbols/tests/editor.lua",
        ROOT / "phase95g5/reference_v.py",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/ui/picker.rs",
        ROOT / "reference/src/lsp/types.rs",
        ROOT / "reference/src/lsp/client.rs",
        ROOT / "reference/src/plugin/runtime.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def install(root, c, worker, mutant=False):
    (root / "sample.rs").write_text(c["doc"])
    server = root / "fixture"
    server.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "server.py").read_text())
    server.chmod(0o700)
    settings = "wrap = false\n" + c["settings"]
    source = PLUGIN.read_bytes()
    if mutant:
        source = source.replace(b"line = symbol.selection_range.start.line,", b"line = 0,")
    if worker:
        (root / PLUGIN.name).write_bytes(source)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            PLUGIN.name,
            "--grant-symbols",
            "lsp_symbols/LspDocumentSymbols",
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


def respond(root, index=0, **response):
    pending = root / "pending"
    pending.write_bytes(encode(response))
    pending.replace(root / f"response-{index}")


def ready(root, run, worker):
    start(run)
    wait(
        run, lambda s: (root / "opened").exists() and (not worker or "Loaded lsp_symbols" in s[-1])
    )
    if (
        json.loads((root / "client").read_text()).get("hierarchicalDocumentSymbolSupport")
        is not True
    ):
        raise ValueError("missing hierarchical support")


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
        if (root / "sample.rs").read_bytes() != c["doc"].encode():
            raise ValueError("implicit write")


def showing(s):
    return any("Document Symbols" in line and "┌" in line for line in s[:-2])


def frame(screen, c):
    items = []
    selected = None
    count = None
    source = c["doc"].splitlines()
    for line in screen[:-2]:
        if match := re.search(r"(\d+) symbols\b", line):
            count = int(match[1])
        if not re.search("[├└]╴", line):
            continue
        raw = line.split("│", 1)[-1].rsplit("│", 1)[0]
        m = re.search(r"(\d+):(\d+)\s*$", raw)
        if not m:
            raise ValueError("missing symbol position: " + line)
        if "›" in raw:
            selected = len(items)
            target = source[int(m[1]) - 1].strip()
        items.append("".join(raw.replace("›", "").split()))
    if selected is None or count is None:
        raise ValueError("missing selection or count")
    preview = any(
        target in line.split("│", 1)[-1].rsplit("│", 1)[0]
        for line in screen[:-2]
        if "│" in line and "╴" not in line
    )
    return dict(items=items, selected=selected, count=count, preview=preview)


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        respond(root, result=c["symbols"])
        command(run, "LspDocumentSymbols")
        wait(run, lambda s: (root / "sent-0").exists())
        frames = []
        error = ""
        if c["symbols"]:
            wait(run, showing)
            for k in c["keys"]:
                time.sleep(0.065)
                frames.append(frame(rows(run), c))
                keys(run, [k])
            wait(run, lambda s: not showing(s))
            time.sleep(0.1)
        else:
            screen = wait(run, lambda s: "No document symbols found" in s[-1])
            error = screen[-1].strip().removeprefix("! ").removeprefix("Warning: ")
        current = rows(run)
        bar = current[-2]
        if "sample.rs" not in bar or showing(current) or "failed" in current[-1].lower():
            raise ValueError(current[-2:])
        return dict(
            name=c["name"],
            frames=frames,
            error=error,
            mode=bar.strip().split()[0],
            position=re.search(r"\d+:\d+$", bar)[0],
            file="sample.rs",
            dirty="[+]" in bar,
        )


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(data):
    for field, value in [
        ("frames", []),
        ("position", "wrong"),
        ("dirty", True),
        ("error", "bad"),
        ("mode", "bad"),
    ]:
        yield [dict(data[0], **{field: value}), *data[1:]]
    yield data[:-1]
    yield data[::-1]
    rows = data[0]["frames"][0]["items"]
    yield [dict(data[0], frames=[dict(data[0]["frames"][0], items=rows[::-1])]), *data[1:]]
    yield [dict(data[0], frames=[dict(data[0]["frames"][0], preview=False)]), *data[1:]]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="symbols-"))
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
                if not first[0]["frames"][0]["items"] or encode(changed) == encode(first[0]):
                    raise ValueError("missed wrong symbol selection")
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
