"""Pin the independent Rust observations and the private input commitments once."""

import json
import sys
from copy import deepcopy
from pathlib import Path
import secrets
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, PROFILES, PIN, REF, verify, observer
from cases import public, variants
from harness import original, digest, encode, challenge, compare

STORE = Path.home() / ".cache/red-k1-pilot"
BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    return {
        p.name: digest(p.read_bytes())
        for p in [
            *(
                HERE / name
                for name in (
                    "abi.md",
                    "contract.md",
                    "build.py",
                    "observe.rs",
                    "oracle.rs",
                    "cases.py",
                    "harness.py",
                    "freeze.py",
                )
            ),
            *(REF / "src/plugin/lua/templates" / name for name in ("command.lua", "agent.lua")),
            REF / "src/plugin/host_api.json",
            HERE.parent / "phase8/terminal.py",
        ]
    }


def hidden(data):
    seed = int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little")
    return list(variants(seed))


def receipts(cases, rows):
    return [
        dict(name=name, input=digest(encode(steps)), output=digest(encode(row)))
        for (name, steps), row in zip(cases, rows, strict=True)
    ]


def fixed():
    verify()
    d = json.loads(BASE.read_bytes())
    if (
        d["protected"] != protected()
        or d["source"] != PIN
        or d["trace"] != digest(TRACE.read_bytes())
    ):
        raise ValueError("reference drift")
    return d


def freeze():
    verify()
    if BASE.exists() or TRACE.exists():
        raise ValueError("observations already exist")
    STORE.mkdir(exist_ok=True, parents=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="plugins-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(
        source=PIN,
        protected=protected(),
        cohort=folder.name,
        binaries={p: digest(observer(p).read_bytes()) for p in PROFILES},
    )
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
                        raise RuntimeError("private reference failed") from None
                    raise
                print(label, p, run, len(rows), flush=True)
        data[label] = receipts(cases, first)
        if label == "public":
            data["faults"] = challenge(first)
            changed = deepcopy(cases[:1])
            handler = changed[0][1][0]
            handler["source"] = handler["source"].replace('args.name or "world"', '"world"')
            for profile in PROFILES:
                actual = original(profile, changed)
                if actual == first[:1] or actual[0][1][-1]["notice"] != "Hello, world":
                    raise ValueError("missed an ignored named argument in a live Lua handler")
            data["handler_mutation"] = "rejected ignored named argument in both profiles"
            trace = b"".join(encode(r) + b"\n" for r in first)
            data["trace"] = digest(trace)
    verify()
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
