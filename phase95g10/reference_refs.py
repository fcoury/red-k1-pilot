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
WORK = ROOT / ".work/phase95g10"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g5")]
from cases_refs import PLUGIN, public, variants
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
        for p in ("reference_refs.py", "server.py", "cases_refs.py", "contract.md", "abi.md")
    ]
    paths += [
        PLUGIN,
        PLUGIN.parent / "lsp_symbols/tests/editor.lua",
        ROOT / "phase95g5/reference_v.py",
        ROOT / "phase95g7/cases_y.py",
        ROOT / "phase95g9/cases_w.py",
        ROOT / "reference/src/lsp/manager.rs",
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


COMMAND = "LspReferences"


def install(root, c, worker, mutant=False):
    for f, body in c["files"].items():
        p = root / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    server = root / "fixture"
    server.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "server.py").read_text())
    server.chmod(0o700)
    settings = "wrap = false\n" + c["settings"]
    source = PLUGIN.read_bytes()
    if mutant:
        source = source.replace(b"location.file == file", b"false")
    if worker:
        (root / PLUGIN.name).write_bytes(source)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            PLUGIN.name,
            "--grant-references",
            "lsp_symbols/" + COMMAND,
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
        run, lambda s: (root / "opened").exists() and (not worker or "Loaded lsp_symbols" in s[-1])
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


def showing(s):
    return any("References" in line and "┌" in line for line in s[:-2])


def progress(root, run, index, *events):
    data = [dict(token=key, value=dict(kind=kind, title="index")) for key, kind in events]
    temp = root / "step"
    temp.write_text(json.dumps(data))
    temp.replace(root / f"progress-{index}")
    wait(run, lambda s: (root / f"progress-sent-{index}").exists())
    time.sleep(0.12)


def request(root, run, index=0, file="sample.rs"):
    path = root / f"request-{index}"
    wait(
        run,
        lambda s: showing(s) and path.exists() and any("Fetching references..." in r for r in s),
    )
    msg = json.loads(path.read_text())
    p = msg["params"]
    if (
        msg["method"] != "textDocument/references"
        or p.get("textDocument") != {"uri": (root / file).as_uri()}
        or p.get("context") != {"includeDeclaration": True}
        or set(p) != {"position", "context", "textDocument"}
    ):
        raise ValueError("incorrect reference request")
    return msg


def frame(screen, c):
    items = []
    count = selected = preview = None
    for line in screen[:-2]:
        if match := re.search(r"(\d+) references\b", line):
            count = int(match[1])
        if "│" not in line:
            continue
        raw = line.split("│", 1)[-1].rsplit("│", 1)[0]
        m = re.search(r"([\w.-]+\.rs):(\d+):(\d+)", raw)
        if not m:
            continue
        if "›" in raw:
            selected = len(items)
            path = next(f for f in c["files"] if Path(f).name == m[1])
            target = c["files"][path].splitlines()[int(m[2]) - 1].strip()
            preview = any(target in r.split("│", 1)[-1] for r in screen[:-2] if "│" in r)
        items.append("".join(raw.replace("›", "").split()))
    if count is None or not items or selected is None or not preview:
        return None
    return dict(items=items, selected=selected, count=count, preview=preview)


def stable(run, c):
    deadline = time.monotonic() + 7
    old = None
    while time.monotonic() < deadline:
        screen = rows(run)
        if screen == old and showing(screen) and not any("Loading " in r for r in screen):
            value = frame(screen, c)
            if value:
                return value
        old = screen
        time.sleep(0.07)
    raise ValueError(f"unsettled picker {old}")


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        if c["move"]:
            send(run, c["move"])
        if c["wait"]:
            progress(root, run, 0, ("main", "begin"), (2, "begin"))
        command(run, COMMAND)
        if c["wait"]:
            waiting = lambda s: showing(s) and any("Waiting for language server..." in r for r in s)
            wait(run, waiting)
            progress(root, run, 1, ("main", "end"))
            if not waiting(rows(run)) or (root / "request-0").exists():
                raise ValueError("premature request")
            progress(root, run, 2, (2, "end"))
        position = request(root, run)["params"]["position"]
        respond(root, result=c["result"])
        frames = []
        wait(
            run,
            lambda s: not showing(s)
            or any(re.search(r"\d+ references\b", r) and "Loading " not in r for r in s),
        )
        if showing(rows(run)):
            frames.append(stable(run, c))
            if c["query"]:
                send(run, c["query"])
                frames.append(stable(run, c))
            if c["down"]:
                keys(run, ["Down"] * c["down"])
                frames.append(stable(run, c))
            keys(run, ["Enter" if c["accept"] else "Escape"])
            wait(run, lambda s: not showing(s))
        time.sleep(0.14)
        current = rows(run)
        bar = current[-2]
        active = next(name for name in c["files"] if Path(name).name in bar)
        if (root / "request-1").exists():
            raise ValueError("duplicate request")
        return dict(
            name=c["name"],
            frames=frames,
            source=position,
            wait=c["wait"],
            error=current[-1].strip().removeprefix("! "),
            mode=bar.strip().split()[0],
            position=re.search(r"\d+:\d+$", bar)[0],
            file=active,
            dirty="[+]" in bar,
        )


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(data):
    for field, value in [
        ("frames", []),
        ("source", {}),
        ("position", "wrong"),
        ("dirty", True),
        ("error", "bad"),
        ("mode", "bad"),
        ("file", "unknown"),
    ]:
        yield [dict(data[0], **{field: value}), *data[1:]]
    yield data[:-1]
    yield data[::-1]
    yield [*data, data[0]]
    frame = data[0]["frames"][0]
    for field, value in [
        ("items", frame["items"][::-1]),
        ("preview", False),
        ("selected", 1),
        ("count", 0),
    ]:
        yield [dict(data[0], frames=[dict(frame, **{field: value})]), *data[1:]]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="references-"))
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
                changed = record(red(p), cases[4], mutant=True)
                if not first[0]["frames"][0]["items"] or encode(changed) == encode(first[4]):
                    raise ValueError("missed current-line mutation")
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
