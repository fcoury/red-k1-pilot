"""Drive Red's real document outline command in a controlled terminal and stdio server."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import re
import secrets
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g8"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g7")]
from cases_z import PLUGIN, outline, public, variants
from reference_y import (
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
    wait,
    rows,
    keys,
    send,
    end,
    command,
    invoke,
    install,
    ready,
    respond,
    showing,
    frame,
    protected as previous,
)


def protected():
    files = [HERE / p for p in ("reference_z.py", "cases_z.py", "contract.md", "abi.md")]
    files += [
        ROOT / "phase95g7/reference_y.py",
        ROOT / "phase95g7/server.py",
        ROOT / "reference/src/plugin/lua/values.lua",
    ]
    return dict(
        previous=previous(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files}
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, server, args = install(root, c, worker)
        if mutant:
            dest = root / "red/plugins/trial.lua"
            dest.write_bytes(
                PLUGIN.read_bytes().replace(
                    b'local status = #items .. " " .. noun',
                    b'local status = (#items - 1) .. " " .. noun',
                )
            )
        with launch(
            exe, root, [*args, "sample.rs"], settings=cfg, server=None if worker else server
        ) as run:
            ready(root, run, worker)
            yield root, run
            end(run)
        if (root / "sample.rs").read_bytes() != c["doc"].encode():
            raise ValueError("unexpected write")


def status(screen):
    for line in screen:
        match = re.search(
            r"(?:Loading \d+/)?\d+ symbols(?: \(results truncated: first \d+ of \d+\))?", line
        )
        if match:
            return match[0]
    return ""


def show(root, run, c):
    respond(root, result=c["symbols"])
    command(run, "LspDocumentSymbols")
    wait(run, lambda s: (root / "sent-0").exists() and showing(s), seconds=25)


def settled(run, query):
    def visible(s):
        value = status(s)
        if not value or value.startswith("Loading"):
            return False
        items = [r for r in s if re.search("[├└]╴", r)]
        return (len(items) == 1 and query in items[0]) if query else bool(items)

    return wait(run, visible, seconds=30)


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        show(root, run, c)
        query = c["query"]
        if not c["early"]:
            settled(run, "")
        if query:
            send(run, query)
        screen = settled(run, query)

        # A preview is a separate presentation update on the original.
        def presented(s):
            try:
                return frame(s, c)["preview"]
            except ValueError:
                return False

        wait(run, presented)
        screen = settled(run, query)
        view = frame(screen, c)
        keys(run, c["keys"])
        wait(run, lambda s: not showing(s))
        if c["keys"] == ["Enter"] and query and query != "item0000":
            wait(run, lambda s: not s[-2].rstrip().endswith(" 1:1"))
        current = rows(run)
        bar = current[-2]
        if "sample.rs" not in bar or "failed" in current[-1].lower():
            raise ValueError(current[-2:])
        return dict(
            name=c["name"],
            frames=[view],
            status=status(screen),
            error="",
            mode=bar.strip().split()[0],
            file="sample.rs",
            dirty="[+]" in bar,
            position=re.search(r"\d+:\d+$", bar)[0],
        )


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(data):
    for field, value in [
        ("frames", []),
        ("status", "missing"),
        ("position", "wrong"),
        ("dirty", True),
        ("error", "bad"),
        ("mode", "bad"),
    ]:
        yield [dict(data[0], **{field: value}), *data[1:]]
    yield data[:-1]
    yield data[::-1]
    for field, value in [
        ("selected", 2),
        ("preview", False),
        ("items", list(reversed(data[7]["frames"][0]["items"]))),
    ]:
        yield [
            *data[:7],
            dict(data[7], frames=[dict(data[7]["frames"][0], **{field: value})]),
            *data[8:],
        ]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="outlines-"))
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
                changed = record(red(p), cases[1], mutant=True)
                if not first[0]["frames"][0]["items"] or encode(changed) == encode(first[1]):
                    raise ValueError("missed incorrect batch count")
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
