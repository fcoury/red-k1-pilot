"""Record native mouse input, both panes and the surviving cursor with unmodified Red."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import random
import secrets
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g17"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"
sys.path.insert(0, str(HERE))
from cases_press import cells, press, public, FIRST, OTHER
import reference_scopes as prior
from reference_scopes import (
    STORE,
    PROFILES,
    red,
    compare,
    receipts,
    encode,
    digest,
    PLUGIN,
    launch,
    start,
    end,
    rows,
    send,
    keys,
    command,
    wait,
    request,
    requests,
    respond,
    serve,
    frame,
    activate,
    divide,
    resize,
    focus,
    perform,
)
from reference_jump import mouse


def protected():
    paths = [HERE / p for p in ("reference_press.py", "cases_press.py", "contract.md", "abi.md")]
    paths += [
        ROOT / "reference/src/editor/mouse.rs",
        ROOT / "phase95g14/reference_jump.py",
        ROOT / "phase95g14/cases_jump.py",
    ]
    return dict(
        prior=prior.protected(),
        files={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths},
    )


def install(root, c, vm=None, mutant=False):
    config, flags = prior.install(root, c, vm)
    if vm:
        flags += ["--grant-split-jumps", "barbecue"]
    if mutant:
        plugin = root / "red/plugins/trial.lua"
        plugin.write_text(
            plugin.read_text().replace("symbol.selection_range.start.", "symbol.range.start.")
        )
    return config, flags


@contextmanager
def opened(exe, c, vm=None, mutant=False, modify=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, flags = install(root, c, vm, mutant)
        if modify:
            modify(root, flags)
        with launch(
            exe,
            root,
            flags + list(c["files"]),
            settings=cfg,
            server=None if vm else root / "fixture",
        ) as run:
            start(run)
            if vm:
                wait(run, lambda s: "Loaded barbecue" in s[-1])
            yield root, run
            end(run)
        for path, body in c["files"].items():
            if (root / path).read_bytes() != body.encode():
                raise ValueError("unexpected write")


def pane(run, side):
    if f"[{side+1}/2]" not in rows(run)[-2]:
        focus(run)
        wait(run, lambda s: f"[{side+1}/2]" in s[-2])


def prepare(root, run, c):
    first = activate(root, run, c)
    if c["width"] != 80:
        resize(run, c["width"], 24)
    divide(run, c)
    if not c["same"]:
        request(root, run, 2, OTHER)
    later = serve(root, run, c, 2)
    if set(later) != (set() if c["same"] else {OTHER}):
        raise ValueError("wrong split document")
    for side, motion in [(1 - c["side"], c["other_move"]), (c["side"], c["move"])]:
        pane(run, side)
        send(run, motion)
        time.sleep(0.09)
    if c["inactive"]:
        pane(run, 1 - c["side"])
    return first, sorted(set(later)), len(later) + 2


def point(screen, c):
    side = c["side"]
    y = 1
    x = 1
    line = screen[0]
    if c["axis"] == "vsplit":
        left, right = line.split("│", 1)
        line = right if side else left
        if side:
            x += cells(left) + 1
    elif side:
        y = next(i for i, row in enumerate(screen) if row.startswith("───")) + 2
        line = screen[y - 1]
    module, free = c["symbols"][FIRST if c["same"] or not side else OTHER]
    parent = module["children"][0]
    labels = {
        "parent": parent["name"],
        "method": parent["children"][0]["name"],
        "module": module["name"],
        "free": free["name"],
        "file": "paint.rs" if c["same"] or not side else "scale.rs",
        "marker": "…",
    }
    if c["part"] == "cell":
        return x + c["offset"], y
    label = labels.get(c["part"], c["part"])
    if label not in line:
        raise ValueError(f'{c["name"]} missing {label} in {line}')
    return x + cells(line[: line.rindex(label)]) + c["offset"], y


def record(exe, c, worker=None, mutant=False):
    with opened(exe, c, worker, mutant) as (root, run):
        first, more, n = prepare(root, run, c)
        initial = frame(run, c)
        x, y = point(rows(run), c)
        if not 1 <= x <= c["width"]:
            raise ValueError("outside terminal")
        mouse(run, x, y, c["button"], c["suffix"])
        after = frame(run, c)
        focus(run)
        other = frame(run, c)
        if len(requests(root)) != n:
            raise ValueError("extra outline request")
        return dict(
            name=c["name"],
            startup=first,
            split=more,
            point=[x, y],
            initial=initial,
            frames=[after, other],
        )


def challenge(data):
    n = 0
    for key, value in [("point", [0, 0]), ("startup", []), ("initial", None), ("frames", [])]:
        try:
            compare(data, [dict(data[0], **{key: value}), *data[1:]])
        except ValueError:
            n += 1
        else:
            raise ValueError("altered observation accepted")
    first = data[0]["frames"][0]
    for key, value in [
        ("trails", first["trails"][::-1]),
        ("body", []),
        ("position", "0:0"),
        ("active", 3 - first["active"]),
        ("divider", None),
        ("mode", "insert"),
        ("file", "wrong"),
        ("dirty", True),
        ("error", True),
    ]:
        changed = dict(data[0], frames=[dict(first, **{key: value}), data[0]["frames"][1]])
        try:
            compare(data, [changed, *data[1:]])
        except ValueError:
            n += 1
        else:
            raise ValueError(f"missed fault in {key}")
    for altered in [data[:-1], data[::-1], [*data, data[0]]]:
        try:
            compare(data, altered)
        except ValueError:
            n += 1
        else:
            raise ValueError("missed membership fault")
    return n


def hidden(data):
    rng = random.Random(int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little"))
    cases = []
    for i in range(16):
        words = rng.sample(
            [
                "Node",
                "make",
                "edit",
                "line",
                "Pen",
                "Ink",
                "shade",
                "hue",
                "go",
                "merge",
                "path",
                "Brush",
            ],
            10,
        )
        cases.append(
            press(
                f"press-{i}",
                rng.choice(["split", "vsplit"]),
                side=i % 2,
                same=bool(i % 3 == 0),
                inactive=bool(i % 4 != 0),
                width=rng.randrange(85, 111),
                first=words[:5],
                other=words[5:],
                light=bool(i % 2),
                part=rng.choice(["method", "parent"]),
                offset=rng.choice([-2, 0, 1]),
                button=rng.choice([0, 4, 8, 16]),
            )
        )
    return cases


def fixed():
    data = json.loads(BASE.read_bytes())
    if data["protected"] != protected() or data["trace"] != digest(TRACE.read_bytes()):
        raise RuntimeError("reference drift")
    return data


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("already frozen")
    WORK.mkdir(parents=True, exist_ok=True)
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="press-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for profile in PROFILES:
            for trial in (1, 2):
                try:
                    with ThreadPoolExecutor(max_workers=5) as pool:
                        results = list(pool.map(lambda c: record(red(profile), c), cases))
                    if first is None:
                        first = results
                    compare(first, results)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference failure") from None
                    raise
                print(label, profile, trial, len(results), flush=True)
            if label == "public":
                bad = record(red(profile), cases[0], mutant=True)
                if bad["frames"][0]["position"] == first[0]["frames"][0]["position"]:
                    raise ValueError("missed selection start mutation")
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
        data[label] = receipts(cases, first)
    if protected() != data["protected"]:
        raise RuntimeError("reference changed")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
