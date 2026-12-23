"""Observe the original project results panel and editor focus in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from contextlib import contextmanager
import json
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g24"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
import re
from cases_panel import (
    example,
    public,
    variants,
    EXPORT,
    TITLE,
    DOT,
    TARGET,
    SOURCE,
    TOGGLE,
    ALT,
    F4,
)
import reference_preview as prior
from reference_preview import (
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
    GRANT,
)
from reference_chain import bar_style
from reference_find import launch, start, end, PLUGIN
import tempfile


def protected():
    files = [HERE / p for p in ("reference_panel.py", "cases_panel.py", "contract.md", "abi.md")]
    files += [ROOT / "reference/src" / p for p in ("plugin/panel.rs", "editor.rs", "ui/picker.rs")]
    return dict(
        previous=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in files},
    )


@contextmanager
def panel(exe, c, vm=None, *, mutant=False, modify=None, allow=True, persist=True):
    with tempfile.TemporaryDirectory(prefix="rp", dir="/private/tmp") as d:
        root = Path(d).resolve()
        for path, text in c["files"].items():
            p = root / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        cfg = "wrap=false\n" + ('theme="red-light.json"\n' if c["light"] else "")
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
            if allow:
                args.extend(["--grant-project-panel", GRANT])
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
            line = '    red.ui.update_panel("project-search-results", rows)'
            assert source.count(line) == 1
            source = source.replace(line, "    rows[1],rows[2]=rows[2],rows[1]\n" + line)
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


def key(run, k):
    if k.startswith("resize-"):
        _, w, h = k.split("-")
        run("resize-window", "-t", "pilot", "-x", w, "-y", h)
        wait(run, lambda s: len(s) == int(h))
    elif k in (
        EXPORT,
        "C-w w",
        "C-w l",
        "C-w h",
        "G",
        "g",
        "j",
        "k",
        "q",
        "C-f",
        "C-b",
        "PageUp",
        "PageDown",
    ):
        run("send-keys", "-t", "pilot", *k.split())
    else:
        prior.key(run, k)


def inspect(run, root, width, light=False):
    # A single capture keeps the text and ANSI backgrounds in the same frame.
    data = bar_style("\n".join(rows(run, True)))
    screen = data["text"].splitlines()
    x = max(0, width - 64)
    title = screen[0][x:].rstrip()
    if title != TITLE or visible(screen):
        raise ValueError("missing focused results panel")
    content = []
    selected = None
    offset = 0
    for y, line in enumerate(screen):
        if y and line[x:].startswith(str(root) + "/"):
            path = line[x:].rstrip()
            content.append(path.replace(str(root), "<root>", 1))
            color = next((r for r in reversed(data["colors"]) if r[0] <= offset + x), None)
            if not color:
                raise ValueError("missing panel colors")
            if color[2] == ([198, 123, 129] if light else [96, 96, 101]):
                if selected is not None:
                    raise ValueError("multiple selections")
                selected = y
        offset += len(line) + 1
    bar = next((s for s in reversed(screen) if "NORMAL" in s and "ink.txt" in s), None)
    if not bar or not re.search(r"\d+:\d+$", bar):
        raise ValueError("missing editor status")
    return dict(
        title=title,
        left=x,
        rows=content,
        selected=selected,
        dirty="[+]" in bar,
        position=bar.split()[-1],
        mode="NORMAL",
    )


def snapshot(run, root, w, light):
    wait(run, lambda s: TITLE in s[0] and not visible(s))
    time.sleep(0.13)
    return inspect(run, root, w, light)


def begin(run, c):
    if c["width"] != 80 or c["height"] != 24:
        key(run, f"resize-{c['width']}-{c['height']}")
    if c["dirty"]:
        send(run, "iDraft<Esc>")
        wait(run, lambda s: "[+]" in s[-2])
    command(run, "ProjectSearch")
    capture(run, "")
    if c["query"]:
        send(run, c["query"])
        capture(run, c["query"])
    for k in c["before"]:
        key(run, k)
        time.sleep(0.25 if k == TOGGLE else 0.14)


def export(run):
    key(run, EXPORT)
    wait(run, lambda s: visible(s) and TITLE in s[0])
    time.sleep(0.1)


def record(exe, c, worker=None, mutant=False):
    with panel(exe, c, worker, mutant=mutant) as (root, run):
        begin(run, c)
        export(run)
        for k in c["after"]:
            key(run, k)
            time.sleep(0.28)
        s = rows(run)
        modal = dict(
            visible=visible(s),
            title=TITLE in s[0],
            query=prompt(s, worker),
            status=status(s),
            literal=badge(s),
        )
        key(run, c["dismiss"])
        w = c["width"]
        views = [snapshot(run, root, w, c["light"])]
        for k in c["steps"]:
            key(run, k)
            if k.startswith("resize-"):
                w = int(k.split("-")[1])
            views.append(snapshot(run, root, w, c["light"]))
        key(run, "q")
        wait(run, lambda s: TITLE not in s[0])
        final = frame(run, c, 0)
        state = [picker_history(root, worker), history(root, worker), saved(root, worker)]
    return dict(name=c["name"], picker=modal, views=views, final=final, state=state)


def challenge(data):
    x = data[0]
    bad = [data[:-1], data[::-1], [*data, data[0]]]

    def change(**fields):
        bad.append([dict(x, **fields), *data[1:]])

    for field, value in (
        ("visible", False),
        ("title", False),
        ("query", "wrong"),
        ("literal", True),
        ("status", "bad"),
    ):
        change(picker=dict(x["picker"], **{field: value}))
    shown = x["views"][0]
    for field, value in (
        ("title", "wrong"),
        ("left", 1),
        ("rows", []),
        ("rows", shown["rows"][::-1]),
        ("selected", 2),
        ("position", "2:1"),
        ("dirty", True),
        ("mode", "INSERT"),
    ):
        change(views=[dict(shown, **{field: value})])
    for field, value in (
        ("file", "wrong"),
        ("mode", "INSERT"),
        ("position", "0:0"),
        ("dirty", True),
        ("error", True),
    ):
        change(final=dict(x["final"], **{field: value}))
    change(state=[["forged"], [], None])
    change(views=[])
    for altered in bad:
        try:
            compare(data, altered)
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
        seed="d6774a685cc88dbfa9eec72040469798e5c663ebb5a1c7ed60f6c2c9cecd9aed",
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
                    raise ValueError("missed reordered export")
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
