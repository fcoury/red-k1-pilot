"""Observe the query, visible rows, selection and selected-line preview."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import contextmanager
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g23"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
import re
from cases_preview import (
    sample,
    DOT,
    TARGET,
    SOURCE,
    TOGGLE,
    OLD,
    NEW,
    DEL,
    ALT,
    F4,
    NEXT,
    PREV,
    public,
    variants,
)
import reference_literal as prior
from reference_literal import (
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
    rows,
    visible,
    status,
    history,
    frame,
    capture,
    picker_history,
    prompt,
    press,
    saved,
    badge,
    PLACEHOLDER,
    GRANT,
)


def protected():
    files = [
        HERE / n for n in ("reference_preview.py", "cases_preview.py", "abi.md", "contract.md")
    ]
    files += [
        ROOT / "reference/src" / p
        for p in ("ui/picker.rs", "ui/list.rs", "editor.rs", "editor/workspace_search.rs")
    ]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False, *, modify=None, persist=True):
    def configure(root, script, args):
        if mutant:
            old = "red.state.preview = not red.state.preview"
            text = script.read_text()
            assert text.count(old) == 1
            script.write_text(text.replace(old, "red.state.preview = true"))
        if modify:
            modify(root, script, args)

    with prior.opened(
        exe, c, worker, grant=c["grant"], navigate=c["navigate"], modify=configure, persist=persist
    ) as pair:
        yield pair


def key(run, k):
    if k in (ALT, F4, NEXT, PREV, "C-d", "C-u"):
        run("send-keys", "-t", "pilot", k)
    elif k.startswith("resize-"):
        _, width, height = k.split("-")
        run("resize-window", "-t", "pilot", "-x", width, "-y", height)
        wait(run, lambda s: len(s) == int(height) and visible(s))
    else:
        prior.key(run, k)


def read(s, worker):
    matches = []
    selected = None
    preview = []
    for line in s:
        for cell in line.split("│")[1:-1]:
            if m := re.search(r"\bblue\.txt\s+lib/:(\d+):(\d+)", cell):
                hit = [int(m[1]), int(m[2])]
                if "›" in cell:
                    if selected is not None:
                        raise ValueError("multiple selections")
                    selected = hit
                matches.append(hit)
            elif re.fullmatch(r"v\d{2} .+", cell.strip()):
                preview.append(cell.strip())
    label = status(s)
    if bool(matches) != (selected is not None):
        raise ValueError("missing selection")
    if label.endswith("matches") and (label != "0 matches") != bool(matches):
        raise ValueError("incomplete list")
    return dict(
        query=prompt(s, worker),
        status=label,
        literal=badge(s),
        items=matches,
        selected=selected,
        preview=preview,
    )


def observe(run, worker, c):
    def settled(s):
        label = status(s)
        return (
            visible(s)
            and prompt(s, worker) is not None
            and (label == "Type to search" or label.endswith("matches") or label == "regex error")
        )

    time.sleep(0.18)
    s = wait(run, settled)
    time.sleep(0.08)
    s = wait(run, settled)
    result = read(s, worker)
    selection = result["selected"]
    lines = c["files"][TARGET].splitlines()
    if result["preview"]:
        if not selection or lines[selection[0] - 1] not in result["preview"]:
            raise ValueError("missing selected preview")
        result["preview"] = lines[selection[0] - 1]
    else:
        result["preview"] = None
    return result


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        command(run, "ProjectSearch")
        capture(run, "")
        views = []
        for step in c["steps"]:
            key(run, step)
            views.append(observe(run, worker, c))
        preference = saved(root, worker)
        before = [picker_history(root, worker), history(root, worker)]
        key(run, c["accept"])
        final = frame(run, c, 2 if c["accept"] in ("C-s", "C-v") else 0)
        after = [picker_history(root, worker), history(root, worker)]
        stored = saved(root, worker)
    return dict(
        name=c["name"],
        views=views,
        preference=preference,
        before=before,
        final=final,
        after=after,
        stored=stored,
    )


def challenge(data):
    x = data[0]
    bad = [data[:-1], data[::-1], [*data, data[0]]]

    def change(**fields):
        bad.append([dict(x, **fields), *data[1:]])

    shown, hidden = x["views"]
    for field, value in (
        ("query", "bad"),
        ("literal", True),
        ("status", "wrong"),
        ("preview", "wrong"),
        ("items", shown["items"][1:]),
        ("selected", [2, 5]),
    ):
        change(views=[dict(shown, **{field: value}), hidden])
    change(views=[shown, dict(hidden, preview=shown["preview"])])
    change(views=[shown, dict(hidden, items=shown["items"])])
    for field, value in (
        ("file", "bad"),
        ("dirty", True),
        ("mode", "INSERT"),
        ("error", True),
        ("axis", "horizontal"),
        ("position", "0:0"),
        ("panes", []),
    ):
        change(final=dict(x["final"], **{field: value}))
    change(preference={})
    change(stored={})
    change(before=[])
    change(after=[])
    change(views=[])
    for altered in bad:
        try:
            compare(data, altered)
        except ValueError:
            continue
        raise ValueError("modified observation accepted")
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
        seed="9fe8bdf99905893ea90d0d6110b1e3efccddbc2241659d63f17f74387d76f6c7",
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
                    raise ValueError("missed unchanged preview")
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
