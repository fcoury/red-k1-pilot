"""Collect independent dialog observations with the pinned Red command line."""

import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "phase95")]
from baseline import STORE, PROFILES, guards, compare, receipts, digest, encode, red, environment
from cases_d import TEMPLATE, FILES, public, variants

WORK = ROOT / ".work/phase95d"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ["cases_d.py", "reference_d.py", "contract.md", "abi.md"]]
    paths += [
        ROOT / "phase95/baseline.py",
        TEMPLATE,
        ROOT / "reference/src/editor/plugin_fixture.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def fixture(profile, c, steps):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "ui.lua").write_text(c["source"])
        data = dict(buffers=[dict(name=k, text=v) for k, v in FILES.items()], steps=steps)
        (root / "input.json").write_bytes(encode(data))
        p = subprocess.run(
            [
                red(profile),
                "plugin",
                "try",
                "ui.lua",
                c["command"],
                "--fixture",
                "input.json",
                "--json",
            ],
            env=environment(root),
            cwd=root,
            capture_output=True,
            timeout=10,
        )
        if p.returncode:
            raise ValueError(f"{c['name']} failed: {p.stdout[:250]!r}")
        return json.loads(p.stdout)["data"]


def visible(screen, rows):
    text = "\n".join(rows)
    tokens = [screen["title"], *screen["visible"]]
    if not all(t in text for t in tokens):
        raise ValueError(f"missing visible text {tokens}")
    return tokens


def observe(profile, c):
    steps = []
    frames = []
    for screen in c["screens"]:
        start = fixture(profile, c, steps)
        if not start["dialog"] or start["revision"] != 0:
            raise ValueError("missing dialog " + c["name"])
        frames.append(visible(screen, start["screen"]))
        steps.extend(dict(key=k) for k in screen["keys"])
    if c["command"] != "JumpBuffer":
        steps.append(dict(command="Report"))
    end = fixture(profile, c, steps)
    if end["dialog"] or not end["finished"] or end["pending"] or end["revision"] != 0:
        raise ValueError(f"unfinished {c['name']}")
    if end["text"] != FILES[end["active"]]:
        raise ValueError("changed buffer")
    return dict(
        name=c["name"],
        frames=frames,
        result=end["result"],
        active=end["active"],
        text=end["text"],
        revision=end["revision"],
        dialog=end["dialog"],
    )


def faults(rows):
    for field, v in [
        ("active", "first.rs"),
        ("frames", []),
        ("result", "wrong"),
        ("error", "wrong error"),
        ("revision", 1),
        ("text", "wrong"),
        ("dialog", True),
    ]:
        yield [{**rows[0], field: v}, *rows[1:]]
    yield rows[:-1]
    yield list(reversed(rows))
    yield rows[:1] + rows[:-1]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="dialogs-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for p in PROFILES:
            for run in (1, 2):
                try:
                    rows = [observe(p, c) for c in cases]
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference failure") from None
                    raise
                print(label, p, run, len(rows), flush=True)
            if label == "public":
                original = cases[0]
                bad = {
                    **original,
                    "source": original["source"].replace(
                        "ctx.buffers.open(chosen.id)", "ctx.buffers.open(buffers[1].id)"
                    ),
                }
                if observe(p, bad)["active"] != "first.rs" or rows[0]["active"] != "snow.lua":
                    raise ValueError("missed wrong original row")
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
