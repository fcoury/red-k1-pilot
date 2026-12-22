"""Freeze results from Red's installed-style CLI, without changes to its code."""

import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.append(str(ROOT / "phase8"))
from fixtures import public, variants, TEMPLATE
from terminal import environment

from hashlib import sha256

WORK = ROOT / ".work/phase95"
STORE = Path.home() / ".cache/red-k1-pilot"
TRACE = HERE / "visible.jsonl"
BASE = HERE / "baseline.json"
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"
PROFILES = ("debug", "release")


def digest(data):
    return sha256(data).hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def red(mode):
    return ROOT / ".work/bin" / mode / "red"


def guards():
    for args, value in [(["rev-parse", "HEAD"], PIN), (["status", "--porcelain"], "")]:
        if (
            subprocess.check_output(["git", "-C", ROOT / "reference", *args], text=True).strip()
            != value
        ):
            raise RuntimeError("unexpected Red reference")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "specification/protected.sha256"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    binaries = json.loads((ROOT / "reports/phase-0.json").read_bytes())["binaries"]
    hashes = {p: digest(red(p).read_bytes()) for p in PROFILES}
    if any(hashes[p] != binaries[p + "/red"] for p in PROFILES):
        raise ValueError("original CLI changed")
    paths = [
        TEMPLATE,
        ROOT / "phase8/terminal.py",
        ROOT / "phase9/terminal_checks.py",
        *(HERE / k for k in ("baseline.py", "fixtures.py", "contract.md", "abi.md")),
    ]
    return dict(
        source=PIN,
        binaries=hashes,
        inputs={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths},
    )


def observe(mode, c):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        (root / "edit.lua").write_text(c["source"])
        fixture = dict(
            buffers=[dict(name="doc.md", text=c["text"])],
            steps=[dict(command=n) for n in c["commands"][1:]],
        )
        (root / "input.json").write_bytes(encode(fixture))
        p = subprocess.run(
            [
                red(mode),
                "plugin",
                "try",
                "edit.lua",
                c["commands"][0],
                "--fixture",
                "input.json",
                "--json",
            ],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=12,
        )
        if p.returncode:
            raise ValueError(f"{c['name']} failed {p.stderr[:150]!r} {p.stdout[:220]!r}")
        response = json.loads(p.stdout)
        data = response["data"]
        if (
            not response["ok"]
            or not data["finished"]
            or data["pending"]
            or data["active"] != "doc.md"
        ):
            raise ValueError("incomplete reference journey")
        return dict(
            name=c["name"], text=data["text"], revision=data["revision"], result=data["result"]
        )


def compare(expected, actual):
    if not expected or len(expected) != len(actual):
        raise ValueError("case count")
    for a, b in zip(expected, actual, strict=True):
        if encode(a) != encode(b):
            raise ValueError(f"{a!r} differs from {b!r}")


def challenge(rows):
    changed = []
    for field, v in [("text", "incorrect"), ("revision", -1), ("result", "wrong error")]:
        changed.append([{**rows[0], field: v}, *rows[1:]])
    changed.extend([rows[:-1], list(reversed(rows)), rows[:1] + rows[:-1]])
    for bad in changed:
        try:
            compare(rows, bad)
        except ValueError:
            continue
        raise ValueError("undetected fault")
    return len(changed)


def receipts(cases, rows):
    return [
        dict(name=c["name"], input=digest(encode(c)), output=digest(encode(r)))
        for c, r in zip(cases, rows, strict=True)
    ]


def hidden(data):
    return list(variants(int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little")))


def fixed():
    d = json.loads(BASE.read_bytes())
    if d["reference"] != guards() or d["visible"] != digest(TRACE.read_bytes()):
        raise ValueError("baseline drift")
    return d


def freeze():
    if BASE.exists() or TRACE.exists():
        raise ValueError("baseline already present")
    WORK.mkdir(parents=True, exist_ok=True)
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="documents-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    d = dict(reference=guards(), cohort=folder.name)
    for label, cases in [("public", list(public())), ("reserved", hidden(d))]:
        first = None
        for mode in PROFILES:
            for repeat in (1, 2):
                try:
                    rows = [observe(mode, c) for c in cases]
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("reserved reference failure") from None
                    raise
                print(label, mode, repeat, len(rows), flush=True)
            if label == "public":
                mutated = {**cases[0], "source": cases[0]["source"].replace("✓ ", "! ")}
                if observe(mode, mutated)["text"] != "! 雪\n" or rows[0]["text"] != "✓ 雪\n":
                    raise ValueError("wrong insertion not caught")
        d[label] = receipts(cases, first)
        if label == "public":
            d["rejected"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            d["visible"] = digest(trace)
    if guards() != d["reference"]:
        raise ValueError("input drift")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(d, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
