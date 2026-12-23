"""Compare panel mouse selection, focus and activation in the original and port."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g26"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_click import (
    case,
    public,
    variants,
    click,
    pair,
    DOT,
    TARGET,
    SOURCE,
    TITLE,
    EXPORT,
    F4,
    TOGGLE,
)
import reference_activate as prior
from reference_activate import (
    opened,
    observe,
    reveal,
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
    command,
    send,
    receipts,
    digest,
    encode,
    compare,
)
from live_recall import raw


def protected():
    files = [HERE / p for p in ("reference_click.py", "cases_click.py", "contract.md", "abi.md")]
    files += [
        ROOT / "reference/plugins/project_search.lua",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/plugin/panel.rs",
    ]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


def report(w, button, x, y, suffix):
    column = max(0, w - 64) + x
    return f"\x1b[<{button};{column};{y+1}{suffix}".encode()


def tap(w, event):
    def encode_mouse(suffix):
        return report(w, event["button"], event["column"], event["row"], suffix)

    return encode_mouse("M") + (encode_mouse("m") if event["release"] else b"")


def press(run, w, events):
    events = events if isinstance(events, list) else [events]
    raw(run, b"".join(tap(w, event) if isinstance(event, dict) else event for event in events))


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant=mutant) as (root, run):
        reveal(run, c)
        width = c["width"]
        views = [observe(root, run, width, c["light"])]
        for step in c["steps"]:
            if isinstance(step, str):
                key(run, step)
                if step.startswith("resize-"):
                    width = int(step.split("-")[1])
            else:
                press(run, width, step)
            time.sleep(0.27 if isinstance(step, list) or step == "Enter" else 0.14)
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
        raise ValueError("changed mouse result accepted")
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
        seed="20923cd9ff0b77c4e3e21608b3a6153ccad54972a87b10f9aa871b700668cfae",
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
                    raise ValueError("missed wrong click target")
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
