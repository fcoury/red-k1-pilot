"""Collect independent exit and reopen observations with the pinned Red command line."""

import json
from pathlib import Path
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "phase95")]
from baseline import (
    STORE,
    PROFILES,
    guards,
    compare,
    receipts,
    digest,
    encode,
    red,
    environment,
)
from cases_x import PLUGIN, public, variants

sys.path.insert(0, str(ROOT / "phase95g"))
from verify_g import launch, start, wait, command, end, send, rows

sys.path.insert(0, str(ROOT / "phase95g3"))
from reference_r import frame

WORK = ROOT / ".work/phase95g4"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ("cases_x.py", "reference_x.py", "abi.md", "contract.md")]
    paths += [
        ROOT / "phase95g3/reference_r.py",
        PLUGIN,
        PLUGIN.parent / "session_restore/tests/editor.lua",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/plugin/runtime.rs",
        ROOT / "reference/src/plugin/host.rs",
        ROOT / "reference/src/startup.rs",
        ROOT / "phase95g/verify_g.py",
        ROOT / "phase95e/verify_e.py",
        ROOT / "phase95d/verify_d.py",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def arguments(worker, save):
    return [
        "--plugin-host",
        str(worker),
        "--plugin",
        PLUGIN.name,
        "--plugin-state",
        "state.json",
        "--grant-session-save" if save else "--grant-restore",
        "session_restore",
    ]


def prepare(root, c, worker, mutant):
    for name, text in c["files"].items():
        (root / name).write_bytes(text.encode())
    settings = "wrap = " + str(c["wrap"]).lower()
    if worker:
        (root / PLUGIN.name).write_bytes(PLUGIN.read_bytes())
        return settings
    folder = root / "red/plugins"
    folder.mkdir(parents=True)
    script = PLUGIN.read_bytes()
    if mutant:
        script = script.replace(b"and not buffer.dirty", b"and true")
    (folder / "trial.lua").write_bytes(script)
    return settings + '\n[plugins]\ntrial="trial.lua"'


def saved_session(root, worker):
    if worker:
        path = root / "state.json"
        if path.stat().st_mode & 0o077:
            raise ValueError("non-private state")
        data = json.loads(path.read_bytes())
        return data["owners"]["session_restore"]["latest:" + str(root)]
    return json.loads((root / "red/preferences.json").read_bytes())["plugin_storage"][
        "trial:latest"
    ]


def project(state, root, started):
    if state["cwd"] != str(root) or not started - 2 <= state["saved_at"] <= time.time() + 2:
        raise ValueError("wrong workspace or time")
    state.pop("saved_at")
    state["cwd"] = "$cwd"
    node = state["window_layout"]["root"]
    if not isinstance(node.pop("vx"), int):
        raise ValueError("invalid screen column")
    for b in state["buffers"]:
        p = Path(b["path"])
        if p.parent != root:
            raise ValueError("not a direct child")
        b["path"] = p.name
    return state


def record(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d).resolve()
        settings = prepare(root, c, worker, mutant)
        first = arguments(worker, True) if worker else []
        start_time = time.time()
        with launch(exe, root, [*first, *c["paths"]], settings=settings) as run:
            start(run)
            if worker:
                wait(run, lambda s: "Loaded session_restore" in s[-1])
            else:
                time.sleep(0.12)
            for step in c["steps"]:
                if step.startswith(":"):
                    command(run, step[1:])
                else:
                    send(run, step)
                time.sleep(0.055)
            end(run, c["quit"])
        state = project(saved_session(root, worker), root, start_time)
        disk = {name: (root / name).read_bytes().decode() for name in c["files"]}
        if mutant:
            return state
        if any(b["dirty"] for b in state["buffers"]):
            raise ValueError("dirty file persisted")
        if worker:
            before = (root / "state.json").read_bytes()
        second = arguments(worker, False) if worker else []
        with launch(exe, root, [*second, *c["explicit"]], settings=settings) as run:
            start(run)
            time.sleep(0.25)
            views = [frame(run, c["files"])]
            for _ in range(2):
                command(run, "bn")
                time.sleep(0.055)
                views.append(frame(run, c["files"]))
            end(run)
        if worker and (root / "state.json").read_bytes() != before:
            raise ValueError("read-only launch wrote")
        if any((root / name).read_bytes() != text.encode() for name, text in disk.items()):
            raise ValueError("file changed on restart")
        return dict(name=c["name"], snapshot=state, views=views, disk=disk)


def original(profile, cases):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda c: record(red(profile), c), cases))


def faults(rows):
    for key, val in [
        ("position", "99:99"),
        ("error", "wrong"),
        ("body", []),
        ("mode", "wrong"),
        ("active", "wrong"),
        ("dirty", True),
    ]:
        first, *tail = rows[0]["views"]
        yield [dict(rows[0], views=[dict(first, **{key: val}), *tail]), *rows[1:]]
    for key in ["disk", "snapshot"]:
        yield [dict(rows[0], **{key: {}}), *rows[1:]]
    yield rows[:-1]
    yield list(reversed(rows))
    yield [dict(rows[0], views=rows[0]["views"][:-1]), *rows[1:]]


def challenge(rows):
    n = 0
    for bad in faults(rows):
        try:
            compare(rows, bad)
        except ValueError:
            n += 1
        else:
            raise ValueError("fault accepted")
    return n


def hidden(info):
    return list(variants(int.from_bytes((STORE / info["cohort"] / "seed").read_bytes(), "little")))


def fixed():
    d = json.loads(BASE.read_bytes())
    if d["protected"] != protected() or d["trace"] != digest(TRACE.read_bytes()):
        raise RuntimeError("reference drift")
    return d


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("refusing to overwrite frozen input")
    WORK.mkdir(exist_ok=True, parents=True)
    STORE.mkdir(exist_ok=True, parents=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="capture-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for p in PROFILES:
            for run in (1, 2):
                try:
                    rows = original(p, cases)
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference failure") from None
                    raise
                print(label, p, run, len(rows), flush=True)
            if label == "public":
                changed = record(red(p), cases[0], mutant=True)
                if (
                    not any(b["dirty"] for b in changed["buffers"])
                    or len(first[0]["snapshot"]["buffers"]) != 1
                ):
                    raise ValueError("comparison missed retained dirty file")
        data[label] = receipts(cases, first)
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
    if protected() != data["protected"]:
        raise RuntimeError("reference drift")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
