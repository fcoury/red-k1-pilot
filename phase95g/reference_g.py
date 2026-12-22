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
from cases_g import PLUGINS, install, public, variants

WORK = ROOT / ".work/phase95g"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [HERE / p for p in ["cases_g.py", "reference_g.py", "contract.md", "abi.md"]]
    paths += [
        ROOT / "phase95/baseline.py",
        PLUGINS.parent / "default_config.toml",
        *sorted(PLUGINS.rglob("*.lua")),
        ROOT / "reference/src/editor/plugin_fixture.rs",
        ROOT / "reference/src/plugin/host_api.json",
    ]
    return dict(
        original=guards(),
        extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths},
    )


def original(root, mode, entry, command=None, *, steps=(), files=None):
    args = ["check", entry] if command is None else ["try", entry]
    if command is not None:
        if command:
            args.append(command)
        data = dict(buffers=[dict(name=k, text=v) for k, v in files.items()], steps=steps)
        (root / "input.json").write_bytes(encode(data))
        args.extend(["--fixture", "input.json"])
    p = subprocess.run(
        [red(mode), "plugin", *args, "--json"],
        env=environment(root),
        cwd=root,
        capture_output=True,
        timeout=10,
    )
    reply = json.loads(p.stdout)
    if reply["ok"] != (p.returncode == 0):
        raise ValueError("inconsistent Red result")
    if not reply["ok"]:
        raise ValueError(reply["diagnostic"]["message"])
    return reply["data"]


def visible(c, frame, lines):
    start = next((i for i, r in enumerate(lines) if "┌" in r and c["title"] in r), None)
    if start is None:
        return False
    box = lines[
        start
        + 1 : next(
            (i for i, r in enumerate(lines[start + 1 :], start + 1) if "└" in r),
            len(lines),
        )
    ]
    content = [row.split("│", 1)[-1].rsplit("│", 1)[0].strip() for row in box]
    marked = [r for r in content if r.startswith("›")]
    # The original marks both the query and the row. K1 uses a slash for the query.
    if not any(r[1:].strip() == frame["query"] for r in content if r.startswith(("›", "/"))):
        return False
    if c["owner"] == "buffer_picker" and not any("2 buffers" in row for row in box):
        return False
    if frame["selected"] is None:
        return not any(name in r for name in c["files"] for r in marked)
    if not any(frame["selected"] in r.split() for r in marked if r[1:].strip() != frame["query"]):
        return False
    return frame["preview"] is None or frame["preview"] in content


def observe(profile, c, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        entry = install(root, c["owner"])
        if mutant:
            script = root / entry
            script.write_text(
                script.read_text().replace("ctx.buffers.open(item.data.id)", "ctx.buffers.open(1)")
            )
        for k, v in c["files"].items():
            (root / k).write_text(v)

        def replay(keys):
            return original(
                root,
                profile,
                entry,
                c["command"],
                steps=[dict(key=k) for k in keys],
                files=c["files"],
            )

        for frame, keys in [(c["initial"], []), (c["filtered"], c["keys"])]:
            d = replay(keys)
            if not d["dialog"] or d["revision"] != 0 or not visible(c, frame, d["screen"]):
                raise ValueError(f"wrong frame {c['name']} {frame}: {d['screen']}")
        d = replay([*c["keys"], c["final"]])
        if d["dialog"] or not d["finished"] or d["pending"] or d["revision"] != 0:
            raise ValueError("unfinished " + c["name"])
        if d["text"] != c["files"][d["active"]] or any(
            (root / k).read_bytes() != v.encode() for k, v in c["files"].items()
        ):
            raise ValueError("changed buffer")
        return dict(
            name=c["name"],
            frames=[c["initial"], c["filtered"]],
            active=d["active"],
            text=d["text"],
            revision=d["revision"],
            dialog=d["dialog"],
        )


def faults(rows):
    for field, v in [
        ("active", "one.md"),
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
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="bundles-"))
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
                if (
                    observe(p, original, True)["active"] != "one.md"
                    or rows[0]["active"] != "two.lua"
                ):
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
