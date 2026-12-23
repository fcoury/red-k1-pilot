"""Record clicks on the real Rust breadcrumb bar through a private tmux socket."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import random
import secrets
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g14"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_jump import aim, cells, public, region, sym
import reference_chain as prior
from reference_chain import (
    STORE,
    PROFILES,
    PLUGIN,
    red,
    install,
    launch,
    start,
    wait,
    end,
    rows,
    stable,
    keys,
    send,
    command,
    pair,
    request,
    respond,
    compare,
    receipts,
    digest,
    encode,
    challenge,
)


def protected():
    files = [
        HERE / name for name in ("reference_jump.py", "cases_jump.py", "abi.md", "contract.md")
    ]
    files += [ROOT / "reference/src/editor/mouse.rs", prior.HERE / "cases_chain.py"]
    return dict(
        previous=prior.protected(),
        extra={str(f.relative_to(ROOT)): digest(f.read_bytes()) for f in files},
    )


@contextmanager
def opened(exe, c, vm=None, mutant=False, modify=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, flags = install(root, c, vm)
        if mutant:
            plugin = root / "red/plugins/trial.lua"
            plugin.write_text(
                plugin.read_text().replace("symbol.selection_range.start.", "symbol.range.start.")
            )
        if vm:
            flags += ["--grant-breadcrumb-jumps", "barbecue"]
        if modify:
            modify(root, flags)
        with launch(
            exe,
            root,
            flags + list(c["files"]),
            settings=cfg,
            server=None if vm else root / "fixture",
        ) as run:
            start(run)
            if vm:
                wait(run, lambda s: "Loaded barbecue" in s[-1])
            yield root, run
            end(run)
        for path, body in c["files"].items():
            if (root / path).read_bytes() != body.encode():
                raise ValueError("unexpected write")


def mouse(run, x, y=1, button=0, suffix="M"):
    report = f"\x1b[<{button};{x};{y}{suffix}".encode()
    run("send-keys", "-t", "pilot", "-H", *(f"{b:02x}" for b in report))


def ready(root, run, c):
    a, b = pair(root, run, c)
    for i in range(2):
        respond(root, i, result=c["symbols"])
    wait(run, lambda s: (root / "sent-1").exists())
    if c["move"]:
        send(run, c["move"])
    if c["width"] != 80:
        run("resize-window", "-t", "pilot", "-x", str(c["width"]), "-y", "24")
    wait(run, lambda s: c["label"] in s[0])
    return [a["method"], b["method"]]


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        methods = ready(root, run, c)
        before = stable(run, c)
        text = before["trail"]["text"]
        x = 1 + cells(text[: text.index(c["label"])]) + c["offset"]
        if not 1 <= x <= c["width"]:
            raise ValueError("invalid click column")
        mouse(run, x, button=c["button"], suffix=c["suffix"])
        after = stable(run, c)
        if (root / "request-2").exists():
            raise ValueError("unexpected outline refresh")
        return dict(
            name=c["name"],
            requests=methods,
            initial=before["trail"],
            column=x,
            frames=[after, before],
        )


def hidden(data):
    rng = random.Random(int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little"))
    out = []
    for i in range(16):
        line = rng.randrange(1, 4)
        at = (line, rng.randrange(1, 14))
        name = rng.choice(["origin", "radius", "Frame", "inner::line", "layer"]) + str(
            rng.randrange(50000)
        )
        node = sym(name)
        node["selectionRange"] = region(at, at)
        out.append(
            aim(
                f"spot-{i}",
                name,
                rng.randrange(len(name)),
                rng.choice([0, 4, 8, 16]),
                symbols=[node],
                light=bool(i % 2),
            )
        )
    return out


def fixed():
    d = json.loads(BASE.read_bytes())
    if d["protected"] != protected() or d["trace"] != digest(TRACE.read_bytes()):
        raise RuntimeError("reference drift")
    return d


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("already frozen")
    WORK.mkdir(parents=True, exist_ok=True)
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="clicks-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for profile in PROFILES:
            for trial in (1, 2):
                try:
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        results = list(pool.map(lambda c: record(red(profile), c), cases))
                    if first is None:
                        first = results
                    compare(first, results)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference failure") from None
                    raise
                print(label, profile, trial, len(results), flush=True)
            if label == "public":
                bad = record(red(profile), cases[0], mutant=True)
                if bad["frames"][0]["position"] == first[0]["frames"][0]["position"]:
                    raise ValueError("missed range mutation")
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
            for row in first:
                print(row["name"], row["column"], row["frames"][0]["position"], flush=True)
        data[label] = receipts(cases, first)
    if protected() != data["protected"]:
        raise RuntimeError("reference changed")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
