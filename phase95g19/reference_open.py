"""Observe Enter and Escape through the unchanged project search picker."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import re
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g19"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_open import SOURCE, public, variants
import reference_find as prior
from reference_find import (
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
)


def protected():
    files = [HERE / n for n in ("reference_open.py", "cases_open.py", "abi.md", "contract.md")]
    files += [ROOT / "reference/src/editor.rs", ROOT / "reference/src/unicode_utils.rs"]
    return dict(
        find=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def opened(exe, c, worker=None, mutant=False, *, navigate=True, persist=True, modify=None):
    def configure(root, script, args):
        if worker:
            if persist:
                args.extend(["--plugin-state", ".state"])
            if navigate:
                args.extend(["--grant-project-open", GRANT])
        if mutant:
            src = script.read_text()
            old = 'red.editor.open_location(util.get(item, "data", "location"), target)'
            assert src.count(old) == 1
            script.write_text(
                src.replace(
                    old,
                    'local loc = util.get(item, "data", "location")\n    loc.column=0\n    red.editor.open_location(loc, target)',
                )
            )
        if modify:
            modify(root, script, args)

    with prior.opened(exe, c, worker, modify=configure) as pair:
        yield pair


def history(root, worker):
    path = root / (".state" if worker else "red/preferences.json")
    if not path.exists():
        return []
    data = json.loads(path.read_bytes())
    by_root = (
        data["owners"].get("project_search", {}).get("history_by_cwd", {})
        if worker
        else data.get("plugin_storage", {}).get("trial:history_by_cwd", {})
    )
    return by_root.get(str(root.resolve()), [])


def choose(run, c):
    command(run, "ProjectSearch")
    capture(run, "")
    q = c["queries"][0]
    if c["prior"]:
        send(run, c["prior"])
        capture(run, c["prior"])
        replace(run, c["prior"], q)
    else:
        send(run, q)
    view = capture(run, q)
    if c["down"]:
        keys(run, ["Down"] * c["down"])
        time.sleep(0.12)
        view = capture(run, q)
    if view["selected"] != view["items"][c["down"] : c["down"] + 1] or not view["selected"]:
        raise ValueError("missing marked item")
    return view


def observe(run, c):
    wait(run, lambda s: not visible(s) and "NORMAL" in s[-2] and re.search(r"\d+:\d+$", s[-2]))
    time.sleep(0.18)
    s = rows(run)
    bar = s[-2]
    file = next((Path(p).name for p in c["files"] if Path(p).name in bar), None)
    if not file or visible(s) or "NORMAL" not in bar:
        raise ValueError("missing active file")
    body = [re.sub(r"^\s*\d+ ", "", r) for r in s[:-2] if re.match(r"^\s*\d+ ", r)]
    return dict(
        file=file,
        body=body,
        mode="NORMAL",
        dirty="[+]" in bar,
        position=bar.split()[-1],
        error=bool(re.search("error|failed|denied|changed", s[-1], re.I)),
    )


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        if c["preload"]:
            command(run, "e " + c["path"])
            wait(run, lambda s: Path(c["path"]).name in s[-2])
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2])
        if c["dirty"]:
            send(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        before = choose(run, c)
        keys(run, ["Escape" if c["cancel"] else "Enter"])
        after = observe(run, c)
        history_saved = history(root, worker)
    return dict(name=c["name"], picker=before, after=after, history=history_saved)


def challenge(data):
    first = data[0]
    bad = [data[:-1], data[::-1], [*data, data[0]]]
    for key, value in [
        ("error", True),
        ("dirty", True),
        ("mode", "INSERT"),
        ("file", "wrong"),
        ("position", "0:0"),
        ("body", []),
    ]:
        bad.append([dict(first, after=dict(first["after"], **{key: value})), *data[1:]])
    for key, value in [
        ("title", ""),
        ("status", "wrong"),
        ("query", ""),
        ("items", []),
        ("selected", []),
    ]:
        bad.append([dict(first, picker=dict(first["picker"], **{key: value})), *data[1:]])
    bad.append([dict(first, history=[]), *data[1:]])
    for altered in bad:
        try:
            compare(data, altered)
        except ValueError:
            continue
        raise ValueError("missed altered observation")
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
        seed="773c9d2a8e8f9f345b7919085cdbb2cb18dc994693b12def2be5a818fd9d077c",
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
                if bad["after"]["position"] == first[1]["after"]["position"]:
                    raise ValueError("missed column mutation")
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
