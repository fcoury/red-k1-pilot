"""Freeze independent search, formatting, colors and language-server observations."""

import json
from pathlib import Path
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, ROOT, WORK, PIN, PROFILES, verify, oracle
from harness import RED, compare, challenge, digest, encode, original, observe_sync
from cases import requests, variants, FILES

STORE = Path.home() / ".cache/red-k1-pilot"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    names = [
        "contract.md",
        "cases.py",
        "freeze.py",
        "oracle.rs",
        "build.py",
        "formatter.py",
        "server.py",
        "terminal.py",
        "harness.py",
    ]
    return {name: digest((HERE / name).read_bytes()) for name in names}


def fixed():
    verify()
    data = json.loads(BASE.read_bytes())
    if (
        data["source"] != PIN
        or data["protected"] != protected()
        or data["trace"] != digest(TRACE.read_bytes())
    ):
        raise ValueError("phase 8 reference drift")
    return data


def hidden(data):
    seed = int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little")
    return list(variants(seed))


def receipts(cases, results):
    return [
        dict(name=n, input=digest(encode(c)), output=digest(encode(r)))
        for c, (n, r) in zip(cases, results, strict=True)
    ]


def main():
    verify()
    if BASE.exists() or TRACE.exists():
        raise ValueError("baseline exists")
    STORE.mkdir(exist_ok=True, parents=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="services-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(
        source=PIN,
        cohort=folder.name,
        protected=protected(),
        binaries={p: digest(oracle(p).read_bytes()) for p in PROFILES},
    )
    binaries = json.loads((ROOT / "reports/phase-0.json").read_bytes())["binaries"]
    for label, cases in [("public", list(requests())), ("reserved", hidden(data))]:
        first = None
        for profile in PROFILES:
            program = RED / profile / "red"
            if digest(program.read_bytes()) != binaries[f"{profile}/red"]:
                raise ValueError("terminal drift")
            for repeat in [1, 2]:
                try:
                    rows = original(profile, cases, FILES)
                    if label == "public":
                        rows.extend(
                            [[f"sync-{mode}", observe_sync(program, mode)] for mode in (1, 2)]
                        )
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("reserved reference mismatch") from None
                    raise
                print(label, profile, repeat, len(rows), flush=True)
        data[label] = receipts(cases, first[: len(cases)])
        if label == "public":
            data["challenges"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
    if data["protected"] != protected():
        raise ValueError("reference changed")
    verify()
    TRACE.write_bytes(trace)
    data["trace"] = digest(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
