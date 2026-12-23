"""Record the shipped ProjectSearch command in isolated real terminals."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import re
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g18"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path[:0] = [str(HERE), str(ROOT / "phase95g17")]
from cases_find import PLUGIN, SOURCE, public, variants
import reference_press as previous
from reference_press import (
    STORE,
    PROFILES,
    red,
    compare,
    receipts,
    encode,
    digest,
    launch,
    start,
    end,
    rows,
    command,
    wait,
    send,
    keys,
)

TITLE = "Find in Files"
PLACEHOLDER = "Search workspace files"
EMPTY = "Type to search"
GRANT = "project_search/ProjectSearch"


def protected():
    paths = [HERE / f for f in ("cases_find.py", "reference_find.py", "contract.md", "abi.md")]
    paths += [
        PLUGIN,
        ROOT / "reference/src/editor/workspace_search.rs",
        ROOT / "reference/crates/red-workspace-search/src/lib.rs",
        ROOT / "reference/crates/red-workspace-search/src/index.rs",
    ]
    return dict(
        prior=previous.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths},
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False, grant=GRANT, modify=None):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        for path, body in c["files"].items():
            p = root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body)
        cfg = "wrap=false\n" + ('theme="red-light.json"\n' if c["light"] else "")
        script = PLUGIN.read_bytes()
        if mutant:
            script = script.replace(
                b'local status = count .. " matches"', b'local status = (count+1) .. " matches"'
            )
        if worker:
            dest = root / PLUGIN.name
            args = ["--plugin-host", str(worker), "--plugin", PLUGIN.name]
            if grant:
                args += ["--grant-project-search", grant]
        else:
            dest = root / "red/plugins/trial.lua"
            dest.parent.mkdir(parents=True)
            cfg += '[plugins]\ntrial="trial.lua"'
            args = []
        dest.write_bytes(script)
        if modify:
            modify(root, dest, args)
        with launch(exe, root, [*args, SOURCE], settings=cfg) as run:
            start(run)
            if worker and grant:
                wait(run, lambda s: "Loaded project_search" in s[-1])
            yield root, run
            end(run)
        for path, body in c["files"].items():
            if (root / path).read_bytes() != body.encode():
                raise ValueError("unexpected disk edit")


def visible(s):
    return any("┌" in line and TITLE in line for line in s)


def status(s):
    if EMPTY in "\n".join(s):
        return EMPTY
    for r in s:
        if m := re.search(r"(\d+ matches(?: \(limit reached\))?|Searching \(\d+/500\))", r):
            return m[1]
        if "regex" in r.lower() and ("error" in r.lower() or "invalid" in r.lower()):
            return "regex error"
    return ""


def capture(run, query):
    def done(s):
        label = status(s)
        return (
            visible(s)
            and any((query or PLACEHOLDER) in r and "│" in r for r in s)
            and (
                (
                    label == EMPTY
                    if not query
                    else label.endswith("matches") or label == "regex error"
                )
            )
        )

    wait(run, done)
    time.sleep(0.065)
    s = wait(run, done)
    items = []
    marked = []
    for line in s:
        if "│" not in line:
            continue
        row = line.split("│", 1)[-1].rsplit("│", 1)[0].strip()
        if m := re.search(r"([\w.-]+\.txt)\s+([\w./-]*:\d+:\d+)\s+(.+)", row):
            item = [*m.groups()[:2], m[3].strip()]
            items.append(item)
            if row.startswith("›"):
                marked.append(item)
    if items and len(marked) != 1:
        raise ValueError("missing picker selection")
    return dict(
        query=query or PLACEHOLDER, title=TITLE, status=status(s), items=items, selected=marked
    )


def replace(run, old, new):
    if old:
        run("send-keys", "-t", "pilot", *(["BSpace"] * len(old)))
    if new:
        send(run, new)


def dismiss(run):
    keys(run, ["Escape"])
    s = wait(run, lambda s: not visible(s) and "NORMAL" in s[-2] and "ink.txt" in s[-2])
    return dict(
        file="ink.txt",
        mode="NORMAL",
        dirty="[+]" in s[-2],
        position=s[-2].split()[-1],
        error=bool(re.search("error|failed", s[-1], re.I)),
    )


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        command(run, "ProjectSearch")
        frames = [capture(run, "")]
        old = ""
        for q in c["queries"]:
            replace(run, old, q)
            frames.append(capture(run, q))
            old = q
        return dict(name=c["name"], frames=frames, after=dismiss(run))


def challenge(data):
    first = data[0]
    bad = [data[:-1], data[::-1], [*data, data[0]]]
    for key, value in [
        ("error", True),
        ("dirty", True),
        ("mode", "INSERT"),
        ("file", "wrong"),
        ("position", "0:0"),
    ]:
        bad.append([dict(first, after=dict(first["after"], **{key: value})), *data[1:]])
    target = data[1]
    for key, value in [
        ("title", ""),
        ("status", "wrong"),
        ("query", ""),
        ("items", []),
        ("selected", []),
    ]:
        frames = [target["frames"][0], dict(target["frames"][1], **{key: value})]
        bad.append([first, dict(target, frames=frames), *data[2:]])
    for altered in bad:
        try:
            compare(data, altered)
        except ValueError:
            continue
        raise ValueError("missed changed observation")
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
        seed="f08b1d0ae632d023c54d087c5d5e61600928fea196db4684c48f3d83be0d2ad9",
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
                if bad["frames"][1]["status"] == first[1]["frames"][1]["status"]:
                    raise ValueError("missed guest mutation")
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
