"""Coordinator only. Freeze the per-key Red trace before any translation."""

import json
from pathlib import Path
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK, HERE, PIN, PROFILES, verify
from cases import public, variations, workload
from harness import replay, compare, commitments, challenge, witnesses, stable, sha

STORE = Path.home() / ".cache/red-k1-pilot"
BASELINE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def oracle(mode):
    return WORK / "target" / mode / "key-trace"


def protected():
    return {
        n: sha((HERE / n).read_bytes())
        for n in [
            "build.py",
            "observe.rs",
            "oracle.rs",
            "contract.md",
            "cases.py",
            "harness.py",
            "freeze.py",
        ]
    }


def dependencies():
    # Also pin the K1 modules shared with previous phases.
    files = []
    for name in ("history", "storage", "text"):
        files.extend((ROOT / "candidate" / name).glob("*.k1"))
    files.append(ROOT / "phase2/unicode.rs")
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted(files)}


def hidden(receipt):
    seed = int.from_bytes((STORE / receipt["cohort"] / "seed").read_bytes(), "little")
    return [(f"H{i:03}", *case) for i, case in enumerate(variations(seed, 54))]


def fixed():
    verify()
    frozen = json.loads(BASELINE.read_bytes())
    if (
        frozen["protected"] != protected()
        or frozen["dependencies"] != dependencies()
        or frozen["trace"] != sha(TRACE.read_bytes())
    ):
        raise RuntimeError("protected sources or reference trace changed")
    return frozen


def freeze():
    verify()
    if TRACE.exists() or BASELINE.exists():
        raise RuntimeError("existing baseline protected")
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    private = Path(tempfile.mkdtemp(dir=STORE, prefix="keys-"))
    (private / "seed").write_bytes(secrets.token_bytes(32))
    receipt = {
        "source": PIN,
        "cohort": private.name,
        "protected": protected(),
        "dependencies": dependencies(),
        "oracles": {m: sha(oracle(m).read_bytes()) for m in PROFILES},
    }
    for group, items in [
        ("visible", list(public())),
        ("reserved", hidden(receipt)),
        ("workload", workload()),
    ]:
        original = None
        for mode in PROFILES:
            for repeat in (1, 2):
                try:
                    current = replay(oracle(mode), items, True)
                    if original is None:
                        original = current
                    compare(original, current)
                    if group == "visible":
                        witnesses(current)
                except Exception:
                    if group == "reserved":
                        raise RuntimeError("private reference mismatch") from None
                    raise
                print(
                    group,
                    mode,
                    repeat,
                    len(items),
                    sum(len(c[-1]) for c in items),
                    "keys",
                    flush=True,
                )
        receipt[group] = commitments(items, original)
        if group == "visible":
            receipt["challenges"] = challenge(original)
            trace = b"".join(
                stable({"id": n, "states": [s for s, _ in rows]}) + b"\n" for n, rows in original
            )
    if protected() != receipt["protected"] or dependencies() != receipt["dependencies"]:
        raise RuntimeError("source drift")
    verify()
    TRACE.write_bytes(trace)
    receipt["trace"] = sha(trace)
    BASELINE.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    freeze()
