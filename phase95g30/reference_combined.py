"""Exercise the shipped combined action on the pinned Rust and native editors."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g30"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_combined import (
    case,
    COMBINE,
    DOT,
    HIDE,
    IGNORE,
    RESET,
    TOGGLE,
    OLD,
    NEW,
    DEL,
    SOURCE,
    TARGET,
    BODY,
    RULES,
    public,
    variants,
)
import reference_ignored as prior
from reference_ignored import (
    GRANT,
    FLAG,
    PROFILES,
    STORE,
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
    observe,
    saved,
    badges,
    PLACEHOLDER,
    filters,
)


def protected():
    files = [
        HERE / n for n in ("cases_combined.py", "reference_combined.py", "contract.md", "abi.md")
    ]
    files.append(ROOT / "reference/plugins/project_search.lua")
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False, *, modify=None, **options):
    def configure(root, script, args):
        if mutant:
            old = "red.state.ignored = enabled"
            text = script.read_text()
            assert text.count(old) == 1
            script.write_text(text.replace(old, "red.state.ignored = not red.state.ignored"))
        if modify:
            modify(root, script, args)

    with prior.opened(exe, c, worker, modify=configure, **options) as pair:
        yield pair


def key(run, k):
    if k == COMBINE:
        run("send-keys", "-t", "pilot", k)
    else:
        prior.key(run, k)


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        command(run, "ProjectSearch")
        capture(run, "")
        start = badges(rows(run))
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
        ("badges", []),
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
    change(start=["+hidden"])
    change(preference=None)
    change(stored=filters(True))
    change(stored=filters(False, True))
    change(stored=filters(True, True, False))
    change(stored=filters(True, False, True))
    change(views=[x["views"][0], dict(x["views"][1], badges=["+ignored", "+hidden"])])
    change(before=[])
    change(after=[])
    change(views=[])
    for altered in bad:
        try:
            compare(data, altered)
        except ValueError:
            continue
        raise ValueError("modified filter observation accepted")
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
        seed="53a8f13ebf1f3844f7f8b84d74bacbd0e677b1e3c26f2d0c55832dc25f5e3814",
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
                bad = record(red(profile), cases[2], mutant=True)
                if bad["views"] == first[2]["views"]:
                    raise ValueError("missed independent flips in mixed state")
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
