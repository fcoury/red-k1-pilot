"""Collect independent service observations with the pinned Red command line."""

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
from cases_e import TEMPLATES, FILES, public, variants

WORK = ROOT / ".work/phase95e"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ["cases_e.py", "reference_e.py", "contract.md", "abi.md"]]
    paths += [
        ROOT / "phase95/baseline.py",
        TEMPLATES / "process.lua",
        TEMPLATES / "debounce.lua",
        ROOT / "reference/src/plugin/lua/fixture.rs",
        ROOT / "reference/src/editor/plugin_fixture.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(), extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}
    )


def fixture(profile, source, cmd, steps, *, defer=(), processes=(), files=FILES):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "service.lua").write_text(source)
        data = dict(
            buffers=[dict(name=k, text=v) for k, v in files.items()],
            steps=steps,
            defer=defer,
            processes=processes,
        )
        (root / "input.json").write_bytes(encode(data))
        p = subprocess.run(
            [
                red(profile),
                "plugin",
                "try",
                "service.lua",
                cmd,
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
            raise ValueError(f"{p.returncode} {p.stdout[:270]!r}")
        return json.loads(p.stdout)["data"]


def observe(profile, c):
    d = fixture(
        profile,
        c["source"],
        "Run",
        c["steps"],
        defer=c.get("defer", []),
        processes=["localtool"] if "tool" in c else [],
    )
    if d["dialog"] or not d["finished"] or d["pending"] or d["timers"] or d["result"] == "pending":
        raise ValueError(f"unfinished {c['name']} {d['calls']}")
    if d["revision"] or d["text"] != FILES["doc.md"]:
        raise ValueError("changed document")
    return dict(
        name=c["name"],
        result=d["result"],
        active=d["active"],
        text=d["text"],
        revision=d["revision"],
    )


def faults(rows):
    for field, v in [
        ("active", "wrong"),
        ("result", "wrong"),
        ("error", "wrong error"),
        ("revision", 1),
        ("text", "wrong"),
    ]:
        yield [{**rows[0], field: v}, *rows[1:]]
    for name in ["cancel", "different-delay", "identity", "stdout", "search"]:
        yield [{**r, "result": "incorrect"} if r["name"] == name else r for r in rows]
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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="services-"))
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
                index = next(i for i, c in enumerate(cases) if c["name"] == "cancel")
                original = cases[index]
                bad = {
                    **original,
                    "source": original["source"].replace("ctx.time.cancel_timeout(a)", ""),
                }
                if rows[index]["result"] != "[ok]" or observe(p, bad)["result"] != "[okbad]":
                    raise ValueError("missed a stale timeout")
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
