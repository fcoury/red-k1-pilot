"""Observe Red's regex filtering, status badge and both storage projections."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import contextmanager
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g22"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_literal import (
    example,
    DOT,
    BODY,
    SOURCE,
    TARGET,
    TOGGLE,
    OLD,
    NEW,
    DEL,
    public,
    variants,
)
import reference_recall as prior
from reference_recall import (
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
)
from reference_find import PLACEHOLDER, GRANT


def protected():
    files = [
        HERE / n for n in ("reference_literal.py", "cases_literal.py", "abi.md", "contract.md")
    ]
    files += [
        ROOT / "reference/src" / p
        for p in ("ui/picker.rs", "preferences.rs", "editor.rs", "editor/workspace_search.rs")
    ]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


def filters(regex):
    return dict(regex=regex, hidden=False, ignored=False, follow=False)


def saved(root, vm):
    path = root / (".state" if vm else "red/preferences.json")
    if not path.exists():
        return None
    data = json.loads(path.read_bytes())
    if vm:
        return data["owners"].get("project_search", {}).get("filters")
    return data.get("plugin_storage", {}).get("trial:filters")


@contextmanager
def opened(
    exe, c, worker=None, mutant=False, *, modify=None, grant=True, navigate=True, persist=True
):
    def configure(root, script, args):
        if worker and grant:
            args.extend(["--grant-project-toggle", GRANT])
        if c["initial"] is not None:
            path = root / (".state" if worker else "red/preferences.json")
            data = json.loads(path.read_bytes())
            value = filters(c["initial"])
            if worker:
                data["owners"]["project_search"]["filters"] = value
            else:
                data["plugin_storage"]["trial:filters"] = value
            path.write_text(json.dumps(data))
        if mutant:
            old = "regex = current.regex,"
            text = script.read_text()
            assert old in text
            script.write_text(text.replace(old, "regex = true,", 1))
        if modify:
            modify(root, script, args)

    with prior.opened(exe, c, worker, modify=configure, navigate=navigate, persist=persist) as pair:
        yield pair


def badge(screen):
    for line in screen:
        if "─" in line and any(
            s in line
            for s in ("matches", "Type to search", "Searching (", "regex", "Invalid regex")
        ):
            if "┌" not in line and "└" not in line and "literal" in line:
                return True
    return False


def key(run, k):
    if k == TOGGLE:
        run("send-keys", "-t", "pilot", "M-r")
    else:
        press(run, k)


def observe(run, worker):
    def settled(s):
        label = status(s)
        return (
            visible(s)
            and prompt(s, worker) is not None
            and (label == "Type to search" or label.endswith("matches") or label == "regex error")
        )

    time.sleep(0.18)
    s = wait(run, settled)
    text = prompt(s, worker)
    view = capture(run, "" if text == PLACEHOLDER else text)
    return dict(view, literal=badge(rows(run)))


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        command(run, "ProjectSearch")
        capture(run, "")
        start = badge(rows(run))
        views = []
        for step in c["steps"]:
            key(run, step)
            views.append(observe(run, worker))
        preference = saved(root, worker)
        before = [picker_history(root, worker), history(root, worker)]
        key(run, c["accept"])
        final = frame(run, c, 2 if c["accept"] in ("C-s", "C-v") else 0)
        after = [picker_history(root, worker), history(root, worker)]
        stored = saved(root, worker)
    return dict(
        name=c["name"],
        start=start,
        views=views,
        preference=preference,
        before=before,
        final=final,
        after=after,
        stored=stored,
    )


def challenge(data):
    x = data[1]
    bad = [data[:-1], data[::-1], [*data, data[0]]]

    def change(**fields):
        bad.append([data[0], dict(x, **fields), *data[2:]])

    for field, value in (
        ("literal", False),
        ("query", "bad"),
        ("title", ""),
        ("status", "wrong"),
        ("items", []),
        ("selected", []),
    ):
        change(views=[x["views"][0], dict(x["views"][1], **{field: value})])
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
    change(start=True)
    change(preference=None)
    change(stored=filters(True))
    change(stored=dict(filters(False), hidden=True))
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
        seed="30bb3e0607a08e62a7e848e8fca8ce7198fd669a063504f047bd6deefcff78f9",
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
                    raise ValueError("missed forced regex")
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
