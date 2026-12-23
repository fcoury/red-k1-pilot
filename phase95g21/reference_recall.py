"""Observe Red's title history separately from the Lua project's per-root list."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import contextmanager
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g21"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_recall import case, public, variants, WORD, OLD, NEW, DEL, SOURCE, TARGET
import reference_split as prior
from reference_split import (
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
)
from reference_find import PLACEHOLDER

TITLE_KEY = "picker:Find in Files"
PICKER_KEY = "picker_history_by_cwd"


def protected():
    files = [HERE / n for n in ("reference_recall.py", "cases_recall.py", "abi.md", "contract.md")]
    files += [ROOT / "reference/src" / p for p in ("ui/picker.rs", "preferences.rs", "editor.rs")]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


def storage(root, c, worker):
    key = str(root.resolve())
    project = {key: c["plugin"]}
    if worker:
        entries = {"history_by_cwd": project, PICKER_KEY: {key: c["entries"]}}
        return root / ".state", dict(red_plugin_state=1, owners=dict(project_search=entries))
    return root / "red/preferences.json", dict(
        plugin_storage={"trial:history_by_cwd": project}, picker_history={TITLE_KEY: c["entries"]}
    )


def picker_history(root, worker):
    path = root / (".state" if worker else "red/preferences.json")
    if not path.exists():
        return []
    data = json.loads(path.read_bytes())
    if worker:
        return (
            data["owners"]
            .get("project_search", {})
            .get(PICKER_KEY, {})
            .get(str(root.resolve()), [])
        )
    return data.get("picker_history", {}).get(TITLE_KEY, [])


@contextmanager
def opened(exe, c, worker=None, mutant=False, *, modify=None, navigate=True, persist=True):
    def configure(root, script, args):
        if persist:
            path, data = storage(root, c, worker)
            path.write_text(json.dumps(data))
            path.chmod(0o600)
        if mutant:
            text = script.read_text()
            before = "function M.search_query(query)"
            assert text.count(before) == 1
            script.write_text(
                text.replace(
                    before, before + '\n    if query == "orchid39" then query = "wrong787" end'
                )
            )
        if modify:
            modify(root, script, args)

    with prior.opened(
        exe, c, worker, grant=c["both"], navigate=navigate, persist=persist, modify=configure
    ) as pair:
        yield pair


def prompt(screen, worker):
    # Red uses the same marker for the selected row and the input below it.
    for line in screen if worker else reversed(screen):
        if "│" not in line:
            continue
        field = line.split("│", 1)[1].rsplit("│", 1)[0]
        if worker and field.startswith(" / "):
            return field[3:].rstrip()
        if not worker and field.startswith("› "):
            return field[2:].rstrip()
    return None


def observe(run, worker):
    def settled(s):
        label = status(s)
        return (
            visible(s)
            and prompt(s, worker) is not None
            and (label == "Type to search" or label.endswith("matches") or label == "regex error")
        )

    # Allow an unchanged key or a no-op at an endpoint without inventing a query event.
    time.sleep(0.16)
    screen = wait(run, settled)
    text = prompt(screen, worker)
    return capture(run, "" if text == PLACEHOLDER else text)


def press(run, key):
    if key in (OLD, NEW, DEL, "Down", "Up", "Enter", "Escape", "C-s", "C-v", "C-c"):
        run("send-keys", "-t", "pilot", key)
    else:
        send(run, key)


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        command(run, "ProjectSearch")
        capture(run, "")
        views = []
        for step in c["steps"]:
            press(run, step)
            views.append(observe(run, worker))
        before = [picker_history(root, worker), history(root, worker)]
        press(run, c["accept"])
        final = frame(run, c, 2 if c["accept"] in ("C-s", "C-v") else 0)
        after = [picker_history(root, worker), history(root, worker)]
    return dict(name=c["name"], views=views, before=before, final=final, after=after)


def challenge(data):
    sample = data[1]
    bad = [data[:-1], data[::-1], [*data, data[0]]]

    def change(**fields):
        bad.append([data[0], dict(sample, **fields), *data[2:]])

    for field, value in (
        ("query", "wrong"),
        ("title", ""),
        ("status", "0 matches"),
        ("items", []),
        ("selected", []),
    ):
        change(views=[dict(sample["views"][0], **{field: value})])
    for field, value in (
        ("file", "bad"),
        ("dirty", True),
        ("mode", "INSERT"),
        ("error", True),
        ("axis", "vertical"),
        ("position", "0:0"),
        ("panes", []),
    ):
        change(final=dict(sample["final"], **{field: value}))
    change(before=[])
    change(after=sample["after"][::-1])
    change(views=[])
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
        seed="999c84bad864875a1263e4a48d05aefc32ceecce23b4f46ce42ecff8eb00a3cf",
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
                    raise ValueError("missed query mutation")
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
