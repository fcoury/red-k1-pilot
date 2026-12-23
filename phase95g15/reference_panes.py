"""Capture split layouts in Red and the candidate through a private tmux socket."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import random
import re
import secrets
import sys
import tempfile
import time
import unicodedata

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g15"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g12")]
from cases_panes import public, case
import reference_bar as prior
from reference_bar import (
    STORE,
    PROFILES,
    red,
    compare,
    receipts,
    encode,
    digest,
    PLUGIN,
    install,
    launch,
    start,
    end,
    rows,
    send,
    wait,
    command,
    keys,
    bar_style,
    ANSI,
)


def protected():
    files = [HERE / p for p in ("reference_panes.py", "cases_panes.py", "contract.md", "abi.md")]
    files.extend([ROOT / "reference/src/window.rs", ROOT / "reference/src/editor/rendering.rs"])
    return dict(
        previous=prior.protected(),
        extra={str(f.relative_to(ROOT)): digest(f.read_bytes()) for f in files},
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False, modify=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        config, flags = install(root, c, worker)
        if worker:
            flags += ["--grant-split-breadcrumbs", "barbecue"]
        if mutant:
            plugin = root / "red/plugins/trial.lua"
            source = plugin.read_bytes()
            plugin.write_bytes(
                source.replace(b'id = "file", text = file,', b'id = "file", text = "WRONG",')
            )
        if modify:
            modify(root, flags)
        with launch(exe, root, flags + list(c["files"]), settings=config) as run:
            start(run)
            if worker:
                wait(run, lambda s: "Loaded barbecue" in s[-1])
            if c["width"] != 80:
                resize(run, c["width"], 24)
            yield root, run
            end(run)
        for path, body in c["files"].items():
            if (root / path).read_bytes() != body.encode():
                raise ValueError("unexpected write")


def resize(run, width, height):
    run("resize-window", "-t", "pilot", "-x", str(width), "-y", str(height))

    def complete(s):
        if len(s) != height or "NORMAL" not in s[-2]:
            return False
        # This status alphabet contains single-cell icons, CJK and accents.
        cells = sum(
            0 if unicodedata.combining(ch) else 2 if unicodedata.east_asian_width(ch) in "WF" else 1
            for ch in s[-2]
        )
        return cells == width - 1

    wait(run, complete)


def focus(run):
    run("send-keys", "-t", "pilot", "C-w", "w")


def perform(run, step):
    if step == "focus":
        focus(run)
    elif step.startswith("resize:"):
        _, width, height = step.split(":")
        resize(run, int(width), int(height))
    elif step.startswith(":"):
        command(run, step[1:])
    else:
        send(run, step)


def capture(raw, c):
    lines = [ANSI.sub("", v).rstrip() for v in raw]
    status = lines[-2]
    match = re.search(r"(\d+:\d+)(?: \[(\d)/2\])?$", status)
    if not match:
        raise ValueError(status)
    files = c["files"]
    file = next((Path(n).name for n in files if Path(n).name in status), None)
    if files and not file:
        raise ValueError(status)
    content = lines[:-2]
    horizontal = next((i for i, s in enumerate(content) if s.startswith("───")), None)
    headers = [0] if horizontal is None else [0, horizontal + 1]
    if "enabled=false" in c["settings"]:
        headers = []
    body = []
    for i, line in enumerate(content):
        if i in headers:
            continue
        body.append([p.strip() for p in line.split("│")])
    return dict(
        trails=[bar_style(raw[i]) for i in headers],
        body=body,
        divider=horizontal,
        active=int(match[2] or 1),
        file=file,
        mode=status.strip().split()[0],
        position=match[1],
        dirty="[+]" in status,
        error=bool(re.search("error|failed", lines[-1], re.I)),
    )


def stable(run, c):
    time.sleep(0.16)
    old = rows(run, True)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        time.sleep(0.07)
        fresh = rows(run, True)
        if old == fresh and "NORMAL" in fresh[-2]:
            return capture(fresh, c)
        old = fresh
    raise ValueError("unstable pane frame")


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        frames = [stable(run, c)]
        for step in c["steps"]:
            perform(run, step)
            frames.append(stable(run, c))
        return dict(name=c["name"], frames=frames)


def faults(data):
    initial, split, *following = data[0]["frames"]
    for key, value in [
        ("trails", []),
        ("body", []),
        ("divider", 1),
        ("dirty", True),
        ("error", True),
        ("mode", "insert"),
        ("position", "0:0"),
        ("active", 1),
        ("file", "wrong.rs"),
        ("trails", split["trails"][::-1]),
        ("trails", split["trails"][:1]),
        ("trails", [dict(t, colors=[]) for t in split["trails"]]),
    ]:
        yield [dict(data[0], frames=[initial, dict(split, **{key: value}), *following]), *data[1:]]
    yield data[:-1]
    yield data[::-1]
    yield [*data, data[0]]
    yield [dict(data[0], frames=[initial]), *data[1:]]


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
        a, b = rng.sample(["main", "menu", "lib", "style", "test", "tree", "list"], 2)
        left = ("src/" * rng.randint(1, 8)) + a + str(rng.randrange(5000)) + ".rs"
        right = ("docs/" * rng.randint(1, 6)) + b + ".md"
        cases.append(
            case(
                f"pair-{i}",
                rng.choice(["split", "vsplit"]),
                ["focus", ":close"],
                first=left,
                second=right,
                width=rng.randrange(65, 108),
                options=rng.choice(["", "nerd_font=false", 'separator=">"']),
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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="panes-"))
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
