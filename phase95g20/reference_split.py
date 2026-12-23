"""Observe both views and their cursors through real Red split actions."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import re
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g20"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_split import SOURCE, public, variants
import reference_open as prior
from reference_open import (
    STORE,
    PROFILES,
    red,
    compare,
    receipts,
    encode,
    digest,
    command,
    wait,
    send,
    keys,
    rows,
    visible,
    capture,
    replace,
    GRANT,
    PLUGIN,
    status,
    choose,
    history,
)

CHORD = {"horizontal": "C-s", "vertical": "C-v"}


def protected():
    files = [HERE / n for n in ("reference_split.py", "cases_split.py", "abi.md", "contract.md")]
    files += [ROOT / "reference/src/window.rs", ROOT / "reference/src/ui/picker.rs"]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def opened(
    exe, c, worker=None, mutant=False, *, grant=True, navigate=True, persist=True, modify=None
):
    def configure(root, script, args):
        if worker and grant:
            args.extend(["--grant-project-split", GRANT])
        if mutant:
            old = 'M.open_item(event.item, "horizontal")'
            source = script.read_text()
            assert source.count(old) == 1
            script.write_text(source.replace(old, 'M.open_item(event.item, "vertical")'))
        if modify:
            modify(root, script, args)

    with prior.opened(exe, c, worker, navigate=navigate, persist=persist, modify=configure) as pair:
        yield pair


def focus(run):
    run("send-keys", "-t", "pilot", "C-w", "w")


def pane(lines):
    return [r.strip() for r in lines if r.strip()]


def frame(run, c, active):
    def done(s):
        return (
            not visible(s)
            and "NORMAL" in s[-2]
            and (f"[{active}/2]" in s[-2] if active else "/2]" not in s[-2])
        )

    wait(run, done)
    time.sleep(0.11)
    s = wait(run, done)
    bar = s[-2]
    file = next((Path(p).name for p in c["files"] if Path(p).name in bar), None)
    position = re.search(r"(\d+:\d+)(?: \[\d/2\])?$", bar)
    if not file or not position:
        raise ValueError("unrecognized file or position")
    body = s[:-2]
    divider = None
    if active and "│" in body[0]:
        axis = "vertical"
        divider = body[0].index("│")
        left, right = zip(*(r.split("│", 1) for r in body))
        text = [pane(left), pane(right)]
    elif active:
        axis = "horizontal"
        divider = next(i for i, r in enumerate(body) if r.startswith("───"))
        text = [pane(body[:divider]), pane(body[divider + 1 :])]
    else:
        axis = "single"
        text = [pane(body)]
    return dict(
        axis=axis,
        divider=divider,
        panes=text,
        file=file,
        active=active,
        position=position[1],
        mode="NORMAL",
        dirty="[+]" in bar,
        error=bool(re.search("error|failed|denied|changed", s[-1], re.I)),
    )


def prepare(run, c):
    if c["preload"]:
        command(run, "e " + c["path"])
        wait(run, lambda s: Path(c["path"]).name in s[-2])
        command(run, "bp")
        wait(run, lambda s: "ink.txt" in s[-2])
    if c["dirty"]:
        send(run, "iDraft<Esc>")
        wait(run, lambda s: "[+]" in s[-2])
    send(run, c["motion"])
    time.sleep(0.09)
    return choose(run, c)


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        picker = prepare(run, c)
        run("send-keys", "-t", "pilot", "Escape" if c["cancel"] else CHORD[c["axis"]])
        frames = [frame(run, c, 0 if c["cancel"] else 2)]
        if not c["cancel"]:
            for side in (1, 2):
                focus(run)
                frames.append(frame(run, c, side))
        saved = history(root, worker)
    return dict(name=c["name"], picker=picker, frames=frames, history=saved)


def challenge(data):
    first = data[0]
    bad = [data[:-1], data[::-1], [*data, data[0]]]
    for key, value in [
        ("error", True),
        ("dirty", True),
        ("mode", "INSERT"),
        ("file", "wrong"),
        ("position", "0:0"),
        ("panes", []),
        ("active", 1),
        ("axis", "vertical"),
        ("divider", 1),
    ]:
        frames = [dict(first["frames"][0], **{key: value}), *first["frames"][1:]]
        bad.append([dict(first, frames=frames), *data[1:]])
    for key, value in [
        ("title", ""),
        ("status", "wrong"),
        ("query", ""),
        ("items", []),
        ("selected", []),
    ]:
        bad.append([dict(first, picker=dict(first["picker"], **{key: value})), *data[1:]])
    bad.append([dict(first, history=[]), *data[1:]])
    bad.append([dict(first, frames=first["frames"][:1]), *data[1:]])
    for modified in bad:
        try:
            compare(data, modified)
        except ValueError:
            continue
        raise ValueError("changed observation accepted")
    return len(bad)


def fixed():
    data = json.loads(BASE.read_bytes())
    if data["protected"] != protected() or digest(TRACE.read_bytes()) != data["trace"]:
        raise ValueError("reference drift")
    return data


def hidden(data):
    seed = (STORE / data["cohort"] / "seed").read_bytes()
    if digest(seed) != data["seed"]:
        raise ValueError("seed drift")
    return list(variants(int.from_bytes(seed, "little")))


def freeze():
    if BASE.exists() or TRACE.exists():
        raise ValueError("already frozen")
    data = dict(
        protected=protected(),
        cohort=(WORK / "cohort").read_text(),
        seed="edbda08cd1b7bb3741e9e28d2dfce8dcac8b9d136e8a61e8069b1c9a00982b93",
    )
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
                        raise RuntimeError("private reference error") from None
                    raise
                print(label, profile, trial, len(results), flush=True)
            if label == "public":
                bad = record(red(profile), cases[1], mutant=True)
                if bad["frames"][0]["axis"] == first[1]["frames"][0]["axis"]:
                    raise ValueError("missed direction mutation")
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
        data[label] = receipts(cases, first)
    if protected() != data["protected"]:
        raise ValueError("changed reference")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
