"""Observe the same stdio requests, terminal panes and files on Rust and K1."""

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
WORK = ROOT / ".work/phase95g16"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g13"), str(ROOT / "phase95g15")]
from cases_scopes import case, public, FIRST, OTHER
import reference_chain as chain
import reference_panes as panes
from reference_chain import (
    STORE,
    PROFILES,
    red,
    compare,
    receipts,
    encode,
    digest,
    PLUGIN,
    launch,
    start,
    end,
    rows,
    send,
    wait,
    command,
    keys,
    bar_style,
    respond,
    request,
)
from reference_panes import resize, focus, perform


def protected():
    paths = [
        HERE / p
        for p in ("reference_scopes.py", "cases_scopes.py", "server.py", "contract.md", "abi.md")
    ]
    paths += [
        ROOT / "reference/src/plugin/document_symbols.rs",
        ROOT / "reference/src/lsp/manager.rs",
    ]
    return dict(
        chain=chain.protected(),
        panes=panes.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths},
    )


def install(root, c, worker=None, mutant=False):
    config, flags = chain.install(root, c, worker, mutant)
    peer = root / "fixture"
    peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "server.py").read_text())
    if worker:
        flags[6:8] = ["--grant-split-breadcrumbs", "barbecue", "--grant-split-symbols", "barbecue"]
    return config, flags


@contextmanager
def opened(exe, c, worker=None, mutant=False, modify=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, flags = install(root, c, worker, mutant)
        if modify:
            modify(root, flags)
        with launch(
            exe,
            root,
            [*flags, *c["files"]],
            settings=cfg,
            server=None if worker else root / "fixture",
        ) as run:
            start(run)
            if worker:
                wait(run, lambda s: "Loaded barbecue" in s[-1])
            yield root, run
            end(run)
        for path, body in c["files"].items():
            if (root / path).read_bytes() != body.encode():
                raise ValueError("unexpected write")


def requests(root):
    order = sorted(root.glob("request-*"), key=lambda p: int(p.name.split("-")[1]))
    return [json.loads(path.read_bytes()) for path in order]


def document(root, c, msg):
    params = msg["params"]
    if msg["method"] != "textDocument/documentSymbol" or list(params) != ["textDocument"]:
        raise ValueError("unexpected request")
    for path in c["files"]:
        if params["textDocument"] == dict(uri=(root / path).as_uri()):
            return path
    raise ValueError("unexpected document")


def serve(root, run, c, index=0):
    until = time.monotonic() + 6
    quiet = time.monotonic() + 0.16
    seen = []
    while time.monotonic() < until:
        current = requests(root)
        if len(current) > index:
            for msg in current[index:]:
                path = document(root, c, msg)
                respond(root, index, result=c["symbols"][path])
                seen.append(path)
                index += 1
            quiet = time.monotonic() + 0.18
        elif time.monotonic() >= quiet and (not index or (root / f"sent-{index-1}").exists()):
            return seen
        time.sleep(0.015)
    raise ValueError("unsettled provider")


def frame(run, c):
    time.sleep(0.15)
    old = rows(run, True)
    deadline = time.monotonic() + 6
    while time.monotonic() < deadline:
        time.sleep(0.065)
        fresh = rows(run, True)
        if fresh != old or "NORMAL" not in fresh[-2]:
            old = fresh
            continue
        result = panes.capture(fresh, c)
        headers = [0] if result["divider"] is None else [0, result["divider"] + 1]
        result["trails"] = [bar_style(fresh[i]) for i in headers]
        return result
    raise ValueError("unstable frame")


def divide(run, c):
    command(run, c["axis"] + ("" if c["same"] else " " + OTHER))
    wait(run, lambda s: "[2/2]" in s[-2])


def activate(root, run, c):
    first = request(root, run, 0, FIRST)
    second = request(root, run, 1, FIRST)
    if first["id"] == second["id"]:
        raise ValueError("activation ids")
    initial = serve(root, run, c)
    if initial != [FIRST, FIRST]:
        raise ValueError("unexpected activation count")
    return initial


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        first = activate(root, run, c)
        if c["width"] != 80:
            resize(run, c["width"], 24)
        initial = frame(run, c)
        divide(run, c)
        if not c["same"]:
            request(root, run, 2, OTHER)
        later = serve(root, run, c, 2)
        if set(later) != (set() if c["same"] else {OTHER}):
            raise ValueError("wrong split request")
        frames = [frame(run, c)]
        for step in c["steps"]:
            perform(run, step)
            frames.append(frame(run, c))
        if len(requests(root)) != 2 + len(later):
            raise ValueError("extra request after resolution")
        return dict(
            name=c["name"], startup=first, split=sorted(set(later)), initial=initial, frames=frames
        )


def faults(data):
    first, *remaining = data[0]["frames"]
    for bad in panes.faults(
        [dict(data[0], frames=[data[0]["initial"], first, *remaining]), *data[1:]]
    ):
        if len(bad) == len(data) and bad[0]["name"] == data[0]["name"]:
            yield [dict(bad[0], frames=bad[0]["frames"][1:]), *bad[1:]]
        else:
            yield bad
    for key, value in [("startup", []), ("split", []), ("initial", None)]:
        yield [dict(data[0], **{key: value}), *data[1:]]
    for key, value in [("text", "wrong"), ("colors", [])]:
        trails = [dict(first["trails"][0], **{key: value}), *first["trails"][1:]]
        yield [dict(data[0], frames=[dict(first, trails=trails), *remaining]), *data[1:]]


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


def hidden(data):
    rng = random.Random(int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little"))
    cases = []
    for i in range(16):
        words = rng.sample(
            [
                "Node",
                "tool",
                "draw",
                "create",
                "read",
                "field",
                "load",
                "ink",
                "save",
                "entry",
                "group",
                "show",
            ],
            10,
        )
        cases.append(
            case(
                f"panel-{i}",
                rng.choice(["split", "vsplit"]),
                [rng.choice(["2j8l", "5j9l", "8j"]), "focus", rng.choice(["2j9l", "8j"])],
                same=bool(i % 3 == 0),
                first=words[:5],
                other=words[5:],
                light=bool(i % 2),
            )
        )
    return cases


def fixed():
    data = json.loads(BASE.read_bytes())
    if data["protected"] != protected() or data["trace"] != digest(TRACE.read_bytes()):
        raise RuntimeError("reference drift")
    return data


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("already frozen")
    WORK.mkdir(parents=True, exist_ok=True)
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="scopes-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for profile in PROFILES:
            for trial in (1, 2):
                try:
                    with ThreadPoolExecutor(max_workers=5) as pool:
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
                if bad["frames"][1]["trails"] == first[0]["frames"][1]["trails"]:
                    raise ValueError("missed guest mutation")
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
        data[label] = receipts(cases, first)
    if protected() != data["protected"]:
        raise RuntimeError("reference changed")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
