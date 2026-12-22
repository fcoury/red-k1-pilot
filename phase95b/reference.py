"""Observe the pinned CLI in a new workspace and isolated home for each case."""

from copy import deepcopy
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "phase95")]
from baseline import STORE, PROFILES, digest, encode, compare, guards, receipts, red, environment
from cases_b import public, variants

WORK = ROOT / ".work/phase95b"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    extra = [HERE / name for name in ("abi.md", "contract.md", "cases_b.py", "reference.py")]
    extra.extend([ROOT / "phase95/baseline.py", ROOT / "reference/src/plugin/host_api.json"])
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in extra}
    )


def observe(profile, c):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        (root / "state.lua").write_text(c["source"])
        fixture = dict(buffers=[dict(name=k, text=v) for k, v in c["files"].items()])
        (root / "data.json").write_bytes(encode(fixture))
        p = subprocess.run(
            [
                red(profile),
                "plugin",
                "try",
                "state.lua",
                "Show",
                "--fixture",
                "data.json",
                "--json",
            ],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=10,
        )
        if p.returncode:
            raise ValueError(f"{c['name']}: {p.stderr[:195]!r}")
        response = json.loads(p.stdout)
        data = response["data"]
        if (
            not response["ok"]
            or not data["finished"]
            or data["pending"]
            or data["active"] not in c["files"]
        ):
            raise ValueError("incomplete reference")
        return dict(
            name=c["name"], **{k: data[k] for k in ("active", "revision", "text", "result")}
        )


def fixed():
    d = json.loads(BASE.read_bytes())
    if protected() != d["protected"] or digest(TRACE.read_bytes()) != d["trace"]:
        raise RuntimeError("changed verification inputs")
    return d


def hidden(d):
    return list(variants(int.from_bytes((STORE / d["cohort"] / "seed").read_bytes(), "little")))


def faults(rows):
    for key in ("result", "text", "active", "revision"):
        mutated = deepcopy(rows)
        mutated[0][key] = "different"
        yield mutated
    for name in ("missing", "frozen", "recency", "cross-undo"):
        mutated = deepcopy(rows)
        next(r for r in mutated if r["name"] == name)["result"] = "incorrect"
        yield mutated
    yield rows[:-1]
    yield list(reversed(rows))


def challenge(rows):
    rejected = 0
    for bad in faults(rows):
        try:
            compare(rows, bad)
        except ValueError:
            rejected += 1
        else:
            raise ValueError("fault accepted")
    return rejected


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("refusing to replace frozen observations")
    WORK.mkdir(exist_ok=True, parents=True)
    STORE.mkdir(exist_ok=True, parents=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="state-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(protected=protected(), cohort=folder.name)
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        expected = None
        for profile in PROFILES:
            for i in (1, 2):
                try:
                    actual = [observe(profile, c) for c in cases]
                    if expected is None:
                        expected = actual
                    compare(expected, actual)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference case failed") from None
                    raise
                print(label, profile, i, len(actual), flush=True)
            if label == "public":
                c = deepcopy(next(c for c in cases if c["name"] == "frozen"))
                c["source"] = c["source"].replace("ctx.snapshot.info()", "ctx.editor.info()")
                if (
                    observe(profile, c)["result"] != "2 2"
                    or next(r for r in expected if r["name"] == "frozen")["result"] != "1 2"
                ):
                    raise RuntimeError("missed a live query substituted for a captured snapshot")
        data[label] = receipts(cases, expected)
        if label == "public":
            data["faults"] = challenge(expected)
            trace = b"".join(encode(r) + b"\n" for r in expected)
            data["trace"] = digest(trace)
    if protected() != data["protected"]:
        raise ValueError("baseline drift")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
