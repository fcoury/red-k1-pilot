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
WORK = ROOT / ".work/phase95g11"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g5")]
from cases_hints import PLUGIN, public, variants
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
        for p in ("reference_hints.py", "server.py", "cases_hints.py", "contract.md", "abi.md")
    ]
    paths += [
        PLUGIN,
        PLUGIN.parent / "inlay_hints/tests/editor.lua",
        ROOT / "phase95g5/reference_v.py",
        ROOT / "phase8/terminal.py",
        ROOT / "reference/src/editor/rendering.rs",
        ROOT / "reference/src/lsp/manager.rs",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/themes/red.json",
        ROOT / "reference/themes/red-light.json",
        ROOT / "reference/src/lsp/types.rs",
        ROOT / "reference/src/lsp/client.rs",
        ROOT / "reference/src/plugin/runtime.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def install(root, c, worker, mutant=False):
    for f, body in c["files"].items():
        p = root / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    server = root / "fixture"
    server.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "server.py").read_text())
    server.chmod(0o700)
    settings = "wrap = " + str(c["wrap"]).lower() + "\n" + c["settings"]
    source = PLUGIN.read_bytes()
    if mutant:
        source = source.replace(b'result .. "=> "', b'result .. "?? "')
    if worker:
        (root / PLUGIN.name).write_bytes(source)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            PLUGIN.name,
            "--grant-inlay-hints",
            "inlay_hints",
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
    data = json.dumps(response, ensure_ascii=False)
    for f in root.rglob("*.rs"):
        data = data.replace(json.dumps("$" + str(f.relative_to(root))), json.dumps(f.as_uri()))
    pending.write_text(data)
    pending.replace(root / f"response-{index}")


def ready(root, run, worker):
    start(run)
    wait(
        run, lambda s: (root / "opened").exists() and (not worker or "Loaded inlay_hints" in s[-1])
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, server, args = install(root, c, worker, mutant)
        with launch(
            exe, root, [*args, *c["files"]], settings=cfg, server=None if worker else server
        ) as run:
            ready(root, run, worker)
            yield root, run
            end(run)
        if any((root / f).read_bytes() != text.encode() for f, text in c["files"].items()):
            raise ValueError("implicit write")


def request(root, run, index=0, file="sample.rs", seconds=6):
    path = root / f"request-{index}"
    wait(run, lambda s: path.is_file(), seconds=seconds)
    msg = json.loads(path.read_bytes())
    assert msg["method"] == "textDocument/inlayHint"
    assert msg["params"]["textDocument"] == {"uri": (root / file).as_uri()}
    assert set(msg["params"]) == {"textDocument", "range"}
    return msg


def details(raw):
    # Check actual terminal styles on the annotation, independently of
    # escape sequences used for syntax highlighting and the cursor.
    fg = None
    italic = bold = False
    text = ""
    styles = []
    for i, part in enumerate(ANSI.split(raw)):
        if i % 2:
            values = list(map(lambda v: int(v or 0), part.replace(":", ";").split(";")))
            while values:
                op = values.pop(0)
                if op == 0:
                    fg, italic, bold = None, False, False
                if op == 1:
                    bold = True
                if op == 22:
                    bold = False
                if op == 3:
                    italic = True
                if op == 23:
                    italic = False
                if op == 39:
                    fg = None
                if op in (38, 48):
                    count = 3 if values.pop(0) == 2 else 1
                    if op == 38:
                        fg = values[:count]
                    del values[:count]
        else:
            text += part
            styles.extend([(fg, italic, bold)] * len(part))
    style = []
    if match := re.search(r" (?:=> |<- \(|\?\? )", text):
        for ink in styles[match.start() + 1 : len(text.rstrip())]:
            if not style or style[-1] != ink:
                style.append(ink)
    return dict(text=text.rstrip().lstrip(" "), ink=style)


def frame(run, number):
    raw = rows(run, True)
    plain = [ANSI.sub("", v).rstrip() for v in raw]
    bar = plain[-2]
    return dict(
        lines=[details(v) for v in raw[:number]],
        mode=bar.strip().split()[0],
        position=re.search(r"\d+:\d+$", bar)[0],
        file="sample.rs" in bar,
        dirty="[+]" in bar,
        error=bool(re.search(r"error|failed", plain[-1], re.I)),
    )


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        count = 2 if "parameter_hints" in c["settings"] else 1
        requests = [request(root, run, i) for i in range(count)]
        n = min(22, len(c["files"]["sample.rs"].splitlines()))
        before = frame(run, n)
        if any(v["ink"] for v in before["lines"]):
            raise ValueError("paint before result")
        for i in range(count):
            respond(root, i, result=c["result"])
        wait(run, lambda s: (root / f"sent-{count-1}").exists())
        # Do not wait for a particular expected label. Both a hidden
        # parameter and an empty result may leave the buffer unchanged.
        time.sleep(0.19)
        until = time.monotonic() + 5
        while time.monotonic() < until:
            current = frame(run, n)
            time.sleep(0.06)
            if frame(run, n) == current:
                break
        else:
            raise ValueError("inlay frame did not settle")
        if (root / f"request-{count}").exists():
            raise ValueError("unexpected refresh")
        if before != dict(current, lines=before["lines"]):
            raise ValueError("cursor, mode or message changed")
        return dict(name=c["name"], ranges=[m["params"]["range"] for m in requests], **current)


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(data):
    for field, value in [
        ("ranges", []),
        ("position", "wrong"),
        ("file", False),
        ("dirty", True),
        ("error", True),
        ("mode", "INSERT"),
        ("lines", []),
    ]:
        yield [dict(data[0], **{field: value}), *data[1:]]
    yield data[:-1]
    yield data[::-1]
    yield [*data, data[0]]
    line = data[0]["lines"][0]
    for bad in [
        dict(line, text="x"),
        dict(line, ink=[]),
        dict(line, ink=[([49, 49, 57], True, False)]),
        dict(line, ink=[([49, 49, 56], False, False)]),
    ]:
        yield [dict(data[0], lines=[bad, *data[0]["lines"][1:]]), *data[1:]]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="hints-"))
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
                if not first[0]["lines"][0]["ink"] or encode(changed) == encode(first[0]):
                    raise ValueError("missed guest label mutation")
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
