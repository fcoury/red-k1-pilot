"""Collect independent startup observations with the pinned Red command line."""

import json
from pathlib import Path
import secrets
import re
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
from cases_r import PLUGIN, public, variants

sys.path.insert(0, str(ROOT / "phase95g"))
from verify_g import launch, start, expect, command, end, keys, send, rows

WORK = ROOT / ".work/phase95g3"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ("cases_r.py", "reference_r.py", "abi.md", "contract.md")]
    paths += [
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


def snapshot(root, c):
    if c["saved"] is None:
        return None
    state = json.loads(encode(c["saved"]))
    state["cwd"] = str(root if state["cwd"] == "$root" else root / "other")
    if c["absolute"]:
        for b in state["buffers"]:
            b["path"] = str(root / b["path"])
    return state


def private(root, state, owner="session_restore"):
    values = {} if state is None else {"latest": state}
    path = root / "store.json"
    path.write_bytes(encode(dict(red_plugin_state=1, owners={owner: values})))
    path.chmod(0o600)
    return path


def frame(run, names):
    view = rows(run)
    status = view[-2].strip()
    active = next((f for f in names if f in status), None)
    if not active and "[No Name]" not in status:
        raise ValueError("unknown buffer " + status)
    return dict(
        active=active,
        mode=status.split()[0],
        position=re.search(r"\d+:\d+$", status)[0],
        dirty="[+]" in status,
        body=[s[4:].rstrip() for s in view[:2]],
    )


def record(exe, c, worker=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for name, text in c["files"].items():
            (root / name).write_bytes(text.encode())
        state = snapshot(root, c)
        script = PLUGIN.read_bytes()
        if mutant:
            script = script.replace(
                b"ctx.editor.restore(saved)",
                b"ctx.editor.restore((function() saved.window_layout.root.buffer_index=0;return saved end)())",
            )
        settings = "wrap = false"
        args = []
        if worker:
            (root / PLUGIN.name).write_bytes(script)
            before = private(root, state).read_bytes()
            args = [
                "--plugin-host",
                str(worker),
                "--plugin-state",
                "store.json",
                "--grant-restore",
                "session_restore",
                "--plugin",
                PLUGIN.name,
            ]
        else:
            folder = root / "red/plugins"
            folder.mkdir(parents=True)
            (folder / "trial.lua").write_bytes(script)
            settings += '\n[plugins]\ntrial="trial.lua"'
            storage = {} if state is None else {"trial:latest": state}
            (root / "red/preferences.json").write_bytes(encode(dict(plugin_storage=storage)))
        with launch(exe, root, [*args, *c["paths"]], settings=settings) as run:
            start(run)
            # Negative cases retain the same initial screen. Wait for the
            # ready handler to settle before any user input can cancel it.
            time.sleep(0.25)
            views = [frame(run, c["files"])]
            if "Failed:" in rows(run)[-1] or "Plugin load failed" in rows(run)[-1]:
                raise ValueError("startup failed")
            for _ in range(3):
                command(run, "bn")
                time.sleep(0.065)
                views.append(frame(run, c["files"]))
            end(run)
        if worker and (root / "store.json").read_bytes() != before:
            raise ValueError("implicit state write")
        if (
            any((root / f).read_bytes() != body.encode() for f, body in c["files"].items())
            or (root / "missing.txt").exists()
        ):
            raise ValueError("implicit document write")
        return dict(name=c["name"], views=views)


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="sessions-"))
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
                    first[0]["views"][0]["active"] != "b.txt"
                    or changed["views"][0]["active"] != "a.txt"
                ):
                    raise ValueError("comparison missed changed active window")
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
