"""Capture the original Red terminal with the original breadcrumb script."""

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
WORK = ROOT / ".work/phase95g13"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g5")]
from cases_chain import PLUGIN, public, variants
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
        HERE / p
        for p in ("server.py", "reference_chain.py", "cases_chain.py", "contract.md", "abi.md")
    ]
    paths += [
        PLUGIN,
        PLUGIN.parent / "barbecue/tests/editor.lua",
        ROOT / "phase95g5/reference_v.py",
        ROOT / "phase8/terminal.py",
        ROOT / "reference/src/editor/rendering.rs",
        ROOT / "reference/src/utils.rs",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/themes/red.json",
        ROOT / "reference/themes/red-light.json",
        ROOT / "reference/src/unicode_utils.rs",
        ROOT / "reference/src/plugin/window_bar.rs",
        ROOT / "reference/src/plugin/document_symbols.rs",
        ROOT / "reference/src/lsp/mod.rs",
        ROOT / "reference/src/plugin/runtime.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def install(root, c, worker=None, mutant=False):
    for name, source in c["files"].items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(source)
    cfg = "wrap = false\n" + c["settings"]
    source = PLUGIN.read_bytes()
    if mutant:
        source = source.replace(b'.. " " .. symbol.name,', b'.. " " .. "WRONG",')
    peer = root / "fixture"
    peer.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "server.py").read_text())
    peer.chmod(0o700)
    if worker:
        (root / PLUGIN.name).write_bytes(source)
        flags = [
            "--plugin-host",
            str(worker),
            "--plugin",
            PLUGIN.name,
            "--grant-breadcrumbs",
            "barbecue",
            "--grant-breadcrumb-symbols",
            "barbecue",
            "--lsp",
            str(peer),
        ]
    else:
        dest = root / "red/plugins/trial.lua"
        dest.parent.mkdir(parents=True)
        dest.write_bytes(source)
        cfg += '\n[plugins]\ntrial="trial.lua"'
        flags = []
    return cfg, flags


@contextmanager
def opened(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, flags = install(root, c, worker, mutant)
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
            if c["width"] != 80:
                run("resize-window", "-t", "pilot", "-x", str(c["width"]), "-y", "24")
            yield root, run
            end(run)
        for path, body in c["files"].items():
            if (root / path).read_bytes() != body.encode():
                raise ValueError("implicit write")


def bar_style(raw):
    bold = False
    fg = bg = None
    text = ""
    colors = []
    for i, part in enumerate(ANSI.split(raw)):
        if i % 2:
            fields = [int(k or 0) for k in part.replace(":", ";").split(";")]
            while fields:
                op = fields.pop(0)
                if op == 0:
                    fg = bg = None
                if op in (0, 1, 22):
                    bold = op == 1
                if op == 39:
                    fg = None
                if op == 49:
                    bg = None
                if op in (38, 48):
                    n = 3 if fields.pop(0) == 2 else 1
                    color = fields[:n]
                    del fields[:n]
                    if op == 38:
                        fg = color
                    else:
                        bg = color
        else:
            for ch in part:
                if not ch.isspace() and (not colors or colors[-1][1:] != [fg, bg, bold]):
                    colors.append([len(text), fg, bg, bold])
                text += ch
    return dict(text=text.rstrip(), colors=colors)


def capture(raw, c):
    lines = [ANSI.sub("", v).rstrip() for v in raw]
    if len(lines) != 24:
        raise ValueError("wrong height")
    bar = lines[-2]
    files = c["files"]
    active = next((name for name in files if Path(name).name in bar), None)
    if files and active is None:
        raise ValueError(bar)
    top = int("enabled=false" not in c["settings"])
    body = [r.lstrip(" ") for r in lines[top:-2]]
    return dict(
        trail=bar_style(raw[0]) if top else None,
        body=body,
        mode=bar.strip().split()[0],
        position=re.search(r"\d+:\d+$", bar)[0],
        file=active,
        dirty="[+]" in bar,
        error=bool(re.search("error|failed", lines[-1], re.I)),
    )


def stable(run, c):
    time.sleep(0.18)
    old = rows(run, True)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        time.sleep(0.07)
        fresh = rows(run, True)
        if old == fresh:
            return capture(fresh, c)
        old = fresh
    raise ValueError("unstable frame")


def request(root, run, index=0, file=None, seconds=6):
    path = root / f"request-{index}"
    wait(run, lambda s: path.is_file(), seconds=seconds)
    msg = json.loads(path.read_bytes())
    expected = (root / file).as_uri() if file else (root / "opened").read_text()
    if msg.get("method") != "textDocument/documentSymbol" or msg.get("params") != dict(
        textDocument={"uri": expected}
    ):
        raise ValueError("wrong document request")
    return msg


def respond(root, index, **value):
    tmp = root / "reply.tmp"
    tmp.write_text(json.dumps(value, ensure_ascii=False))
    tmp.replace(root / f"response-{index}")


def pair(root, run, c):
    path = next(iter(c["files"]))
    a, b = [request(root, run, i, path) for i in (0, 1)]
    if a["id"] == b["id"]:
        raise ValueError("duplicate request")
    return a, b


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        a, b = pair(root, run, c)
        before = stable(run, c)
        for i in range(2):
            respond(root, i, result=c["symbols"])
        wait(run, lambda s: (root / "sent-1").exists())
        frames = [stable(run, c)]
        for step in c["steps"]:
            send(run, step)
            frames.append(stable(run, c))
        if (root / "request-2").exists():
            raise ValueError("cursor triggered new request")
        return dict(
            name=c["name"],
            requests=[a["method"], b["method"]],
            initial=before["trail"],
            frames=frames,
        )


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(data):
    first, *following = data[0]["frames"]
    for key, value in [
        ("body", []),
        ("position", "0:0"),
        ("mode", "other"),
        ("dirty", True),
        ("error", True),
        ("file", "x.rs"),
        ("trail", None),
    ]:
        yield [dict(data[0], frames=[dict(first, **{key: value}), *following]), *data[1:]]
    for key, value in [("colors", []), ("text", "other.rs")]:
        bad = dict(first, trail=dict(first["trail"], **{key: value}))
        yield [dict(data[0], frames=[bad, *following]), *data[1:]]
    yield [dict(data[0], requests=[]), *data[1:]]
    yield [dict(data[0], initial=None), *data[1:]]
    yield data[:-1]
    yield data[::-1]
    yield [*data, data[0]]
    yield [dict(data[0], frames=[first]), *data[1:]]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="chains-"))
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
                if not first[0]["frames"][0]["trail"]["colors"] or encode(changed) == encode(
                    first[0]
                ):
                    raise ValueError("missed symbol mutation")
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
