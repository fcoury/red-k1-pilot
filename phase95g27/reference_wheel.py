"""Compare scrolling and selection in real Rust and K1 terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g27"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_wheel import (
    case,
    public,
    variants,
    wheel,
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
import reference_click as prior
from contextlib import contextmanager
import tempfile
from reference_activate import FLAG
from reference_panel import PLUGIN, launch, start, end
from reference_click import (
    tap,
    report,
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
    files = [HERE / p for p in ("reference_wheel.py", "cases_wheel.py", "contract.md", "abi.md")]
    files += [
        ROOT / "reference/plugins/project_search.lua",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/plugin/panel.rs",
        ROOT / "reference/src/config.rs",
        ROOT / "reference/default_config.toml",
    ]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def opened(exe, c, vm=None, *, mutant=False, modify=None, allow=True, persist=True):
    with tempfile.TemporaryDirectory(prefix="rp", dir="/private/tmp") as d:
        root = Path(d).resolve()
        for path, text in c["files"].items():
            p = root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        cfg = "wrap=false\n" + ('theme="red-light.json"\n' if c["light"] else "")
        if c["lines"] is not None:
            cfg += f"mouse_scroll_lines = {c['lines']}\n"
        if c["margin"] is not None:
            cfg += f"scrolloff = {c['margin']}\n"
        if vm:
            script = root / "project_search.lua"
            args = [
                "--plugin-host",
                str(vm),
                "--plugin",
                script.name,
                "--grant-project-search",
                GRANT,
            ]
            args.extend(["--grant-project-panel", GRANT])
            if allow:
                args.extend([FLAG, GRANT])
            if c["grant"]:
                args.extend(["--grant-project-toggle", GRANT])
            if c["navigate"]:
                args.extend(["--grant-project-open", GRANT])
            if c["both"]:
                args.extend(["--grant-project-split", GRANT])
            if persist:
                args.extend(["--plugin-state", ".state"])
        else:
            script = root / "red/plugins/trial.lua"
            script.parent.mkdir(parents=True)
            cfg += '[plugins]\ntrial="trial.lua"'
            args = []
        source = PLUGIN.read_text()
        if mutant:
            line = "if item.id == event.row.id then"
            assert source.count(line) == 1
            source = source.replace(line, "if true then")
        script.write_text(source)
        if modify:
            modify(root, script, args)
        with launch(exe, root, [*args, SOURCE], settings=cfg) as run:
            start(run)
            if vm:
                wait(run, lambda s: "Loaded project_search" in s[-1])
            yield root, run
            end(run)
        for path, text in c["files"].items():
            if (root / path).read_bytes() != text.encode():
                raise ValueError("unexpected disk edit")


def packet(w, event):
    if not isinstance(event, dict):
        return event
    if "wheel" not in event:
        return tap(w, event)
    return (
        report(
            w, event["wheel"] + event["modifier"], event["column"], event["row"], event["suffix"]
        )
        * event["repeat"]
    )


def press(run, w, events):
    events = events if isinstance(events, list) else [events]
    raw(run, b"".join(packet(w, event) for event in events))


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
        change(views=[*x["views"][:-1], dict(x["views"][-1], **{key: value})])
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
    moved = x["views"][1]
    for values in [dict(rows=moved["rows"][1:]), dict(selected=None), dict(position="2:1")]:
        change(views=[x["views"][0], dict(moved, **values), *x["views"][2:]])
    change(state=[["forged"], [], None])
    change(state=[[], ["forged"], None])
    change(state=[[], [], {"regex": False}])
    change(views=[])
    for altered in bad:
        try:
            compare(data, altered)
        except ValueError:
            continue
        raise ValueError("changed scroll result accepted")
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
        seed="7484e4792a7ca22e81daf4200020ac35e0704359f12192591fe0ebc57ebfda80",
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
                reversed_case = dict(cases[0], steps=[wheel(False)])
                if record(red(profile), reversed_case)["views"] == first[0]["views"]:
                    raise ValueError("missed reversed wheel direction")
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
