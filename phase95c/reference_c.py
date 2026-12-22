"""Collect independent package observations with the pinned Red command line."""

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
from cases_c import public, variants

WORK = ROOT / ".work/phase95c"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ["cases_c.py", "reference_c.py", "contract.md", "abi.md"]]
    paths += [
        ROOT / "phase95/baseline.py",
        ROOT / "reference/src/plugin/lua/values.lua",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def write_package(root, files):
    root.mkdir(exist_ok=True)
    for rel, text in files.items():
        path = root / rel
        if not path.resolve().is_relative_to(root):
            raise ValueError("nonlocal fixture")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())


def request(profile, root, *args):
    run = subprocess.run(
        [red(profile), "plugin", *args, "--json"],
        env=environment(root),
        cwd=root,
        capture_output=True,
        timeout=10,
    )
    doc = json.loads(run.stdout)
    if run.returncode == 0 and doc["ok"]:
        return doc["data"]
    if run.returncode == 1 and not doc["ok"] and doc["diagnostic"]["code"] == "plugin_check_failed":
        return None
    raise ValueError(f"unexpected process result {run.returncode}")


def observe(profile, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        write_package(root / "pkg", c["files"])
        catalog = request(profile, root, "check", "pkg")
        if catalog is not None:
            steps = [{"reload": True}, {"command": "Check"}] if c["reload"] else []
            (root / "fixture.json").write_bytes(encode(dict(steps=steps)))
            report = request(profile, root, "try", "pkg", "Check", "--fixture", "fixture.json")
            if report is not None:
                if c["invalid"] or not report["finished"] or report["pending"]:
                    raise ValueError(f"unexpected success {c['name']}")
                return dict(
                    name=c["name"],
                    owner=catalog["id"],
                    commands=sorted(x["name"] for x in catalog["commands"]),
                    result=report["result"],
                )
        if not c["invalid"]:
            raise ValueError("unexpected reference failure " + c["name"])
        return dict(name=c["name"], error="Plugin load failed")


def faults(rows):
    for field in ["owner", "commands", "result"]:
        yield [{**rows[0], field: "wrong"}, *rows[1:]]
    for case in ["cycle", "import", "store", "old-api", "cache"]:
        yield [{**r, "error": "wrong"} if r["name"] == case else r for r in rows]
    yield rows[:-1]
    yield [*rows[1:], rows[0]]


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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="packages-"))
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
                original = next(c for c in cases if c["name"] == "dotted")
                bad = {
                    **original,
                    "files": {
                        **original["files"],
                        "lib/words.lua": 'return {greet=function() return "stale" end}',
                    },
                }
                if (
                    observe(p, bad)["result"] != "stale"
                    or next(x for x in rows if x["name"] == "dotted")["result"] != "hi 雪"
                ):
                    raise ValueError("missed stale module")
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
