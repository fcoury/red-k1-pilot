"""Record two repetitions per Rust profile before a renderer is written."""

import gzip
import json
from pathlib import Path
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import ROOT, HERE, WORK, PIN, PROFILES, verify, oracle
from harness import sha, replay, compare, commitments, challenge, witnesses, compact
from cases import public, variations, workload

STORE = Path.home() / ".cache/red-k1-pilot"
BASELINE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl.gz"


def protected():
    paths = [
        HERE / name
        for name in ("build.py", "harness.py", "oracle.rs", "cases.py", "contract.md", "freeze.py")
    ]
    paths.extend(ROOT / "phase5" / n for n in ("build.py", "observe.rs"))
    for module in ("keyboard", "history", "storage", "text"):
        paths.extend((ROOT / "candidate" / module).glob("*.k1"))
    paths.append(ROOT / "phase2/unicode.rs")
    return {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in sorted(paths)}


def fixed():
    verify()
    frozen = json.loads(BASELINE.read_bytes())
    if frozen["protected"] != protected() or frozen["trace"] != sha(TRACE.read_bytes()):
        raise ValueError("protected inputs changed")
    return frozen


def hidden(receipt):
    seed = int.from_bytes((STORE / receipt["cohort"] / "seed").read_bytes(), "little")
    return [(f"H{i:03}", *case) for i, case in enumerate(variations(seed, 36))]


def freeze():
    verify()
    if BASELINE.exists() or TRACE.exists():
        raise RuntimeError("baseline exists")
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    private = Path(tempfile.mkdtemp(dir=STORE, prefix="frames-"))
    (private / "seed").write_bytes(secrets.token_bytes(32))
    data = {
        "source": PIN,
        "cohort": private.name,
        "protected": protected(),
        "oracles": {m: sha(oracle(m).read_bytes()) for m in PROFILES},
    }
    for group, cases in [
        ("visible", list(public())),
        ("reserved", hidden(data)),
        ("workload", workload()),
    ]:
        first = None
        for mode in PROFILES:
            for repeat in (1, 2):
                try:
                    rows = replay(oracle(mode), cases)
                    if first is None:
                        first = rows
                    compare(first, rows)
                    if group == "visible":
                        witnesses(rows)
                except Exception:
                    if group == "reserved":
                        raise RuntimeError("reserved reference failed") from None
                    raise
                print(
                    group,
                    mode,
                    repeat,
                    len(cases),
                    "cases",
                    sum(len(fs) for _, fs in rows),
                    "frames",
                    flush=True,
                )
        data[group] = commitments(cases, first)
        if group == "visible":
            data["challenges"] = challenge(first)
            trace = gzip.compress(
                b"".join(
                    json.dumps(
                        {"id": name, "step": i, **compact(f)},
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ).encode()
                    + b"\n"
                    for name, frames in first
                    for i, f in enumerate(frames)
                ),
                mtime=0,
            )
    if data["protected"] != protected():
        raise ValueError("protected source drift")
    verify()
    TRACE.write_bytes(trace)
    data["trace"] = sha(trace)
    BASELINE.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    freeze()
