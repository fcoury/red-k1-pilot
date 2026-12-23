"""Observe panel activation without opening any file outside an isolated project."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import contextmanager
import json
import re
import unicodedata
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g25"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_activate import case, public, variants, DOT, TITLE, EXPORT, TARGET, SOURCE, F4, TOGGLE
import reference_panel as prior
from reference_panel import (
    panel,
    GRANT,
    PROFILES,
    STORE,
    red,
    wait,
    rows,
    visible,
    frame,
    begin,
    export,
    key,
    capture,
    history,
    picker_history,
    saved,
    bar_style,
    command,
    send,
    receipts,
    digest,
    encode,
    compare,
)

FLAG = "--grant-project-panel-open"


def protected():
    files = [
        HERE / p for p in ("reference_activate.py", "cases_activate.py", "contract.md", "abi.md")
    ]
    files += [
        ROOT / "reference/plugins/project_search.lua",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/plugin/panel.rs",
    ]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def opened(exe, c, worker=None, *, mutant=False, modify=None, allow=True, persist=True):
    def setup(root, script, args):
        if worker and allow:
            args.extend([FLAG, GRANT])
        if mutant:
            src = script.read_text()
            test = "if item.id == event.row.id then"
            assert src.count(test) == 1
            script.write_text(src.replace(test, "if true then"))
        if modify:
            modify(root, script, args)

    with panel(exe, c, worker, modify=setup, persist=persist) as pair:
        yield pair


def reveal(run, c):
    begin(run, c)
    export(run)
    for k in c["after"]:
        key(run, k)
        time.sleep(0.31)
    key(run, c["dismiss"])
    wait(run, lambda s: TITLE in s[0] and not visible(s))
    if c["dismiss"] in ("C-v", "C-s"):
        wait(run, lambda s: "[2/2]" in s[-2])
    time.sleep(0.13)


def observe(root, run, w, light):
    data = bar_style("\n".join(rows(run, True)))
    screen = data["text"].split("\n")
    x = max(0, w - 64)

    def left(text, marker):
        start = text.find(marker)
        if start < 0:
            return None
        # The fixtures include combining accents and wide CJK scalars.
        width = sum(
            (
                0
                if unicodedata.combining(ch)
                else 2 if unicodedata.east_asian_width(ch) in ("F", "W") else 1
            )
            for ch in text[:start]
        )
        if width != x:
            raise ValueError("incorrect panel column")
        return start

    if left(screen[0], TITLE) is None or not screen[0].rstrip().endswith(TITLE) or visible(screen):
        raise ValueError("results panel lost")
    selected = None
    locations = []
    offset = 0
    for y, line in enumerate(screen):
        start = left(line, str(root) + "/")
        if y and start is not None:
            name = line[start:].rstrip().replace(str(root), "<root>", 1)
            locations.append(name)
            color = next((r for r in reversed(data["colors"]) if r[0] <= offset + start), None)
            if color and color[2] == ([198, 123, 129] if light else [96, 96, 101]):
                if selected is not None:
                    raise ValueError("multiple selected rows")
                selected = y
        offset += len(line) + 1
    if locations and selected is None:
        raise ValueError("missing selection")
    bar = next((s.strip() for s in reversed(screen) if "NORMAL" in s and ".txt" in s), "")
    position = re.search(r"(\d+:\d+)(?: \[\d/2\])?$", bar)
    if not position or "NORMAL" not in bar:
        raise ValueError("missing status")
    name = next(Path(p).name for p in [SOURCE, TARGET] if Path(p).name in bar)
    return dict(
        title=TITLE,
        selected=selected,
        rows=locations,
        file=name,
        position=position[1],
        mode="NORMAL",
        dirty="[+]" in bar,
        split="[2/2]" in bar,
        error=bool(re.search("error|failed|denied|changed", screen[-1], re.I)),
    )


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant=mutant) as (root, run):
        reveal(run, c)
        width = c["width"]
        views = [observe(root, run, width, c["light"])]
        for k in c["steps"]:
            key(run, k)
            if k.startswith("resize-"):
                width = int(k.split("-")[1])
            if k == "Enter":
                time.sleep(0.27)
                views.append(observe(root, run, width, c["light"]))
        key(run, "q")
        wait(run, lambda s: TITLE not in s[0])
        active = 2 if c["dismiss"] in ("C-s", "C-v") else 0
        last = frame(run, c, active)
        # A tall or narrow file can have a different viewport after closing.
        final = {
            k: last[k] for k in ("file", "mode", "position", "axis", "dirty", "active", "error")
        }
        state = [picker_history(root, worker), history(root, worker), saved(root, worker)]
    return dict(name=c["name"], views=views, final=final, state=state)


def challenge(data):
    x = data[1]
    bad = [data[:-1], data[::-1], [*data, data[0]]]

    def change(**fields):
        bad.append([data[0], dict(x, **fields), *data[2:]])

    for key, value in [
        ("title", "bad"),
        ("selected", 1),
        ("file", "ink.txt"),
        ("position", "2:1"),
        ("mode", "INSERT"),
        ("dirty", True),
        ("split", True),
        ("error", True),
        ("rows", []),
    ]:
        change(views=[x["views"][0], dict(x["views"][-1], **{key: value})])
    for key, value in [
        ("axis", "vertical"),
        ("file", "ink.txt"),
        ("position", "1:1"),
        ("dirty", True),
        ("active", 2),
        ("mode", "INSERT"),
        ("error", True),
    ]:
        change(final=dict(x["final"], **{key: value}))
    change(state=[["forged"], [], None])
    change(state=[[], ["forged"], None])
    change(state=[[], [], {"regex": False}])
    change(views=[])
    for altered in bad:
        try:
            compare(data, altered)
        except ValueError:
            continue
        raise ValueError("changed activation accepted")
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
        seed="65083d267af1d31cfbde658336469472a9815d420e6744d4c9496da5070b1f3e",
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
                if bad["views"] == first[1]["views"]:
                    raise ValueError("missed wrong activation")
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
