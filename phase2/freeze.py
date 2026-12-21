"""Own the reference and input commitments. Never publish the private seed."""

import json
from pathlib import Path
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, MODES, WORK, PIN, verify, sha
from cases import visible, reserved, workload
from harness import compare, challenge, manifest, replay, witnesses, pack

SNAPSHOT = HERE / "baseline-v2.json"
CACHE = Path.home() / ".cache/red-k1-pilot"


def protection():
    names = [
        "oracle.rs",
        "unicode.rs",
        "build.py",
        "cases.py",
        "harness.py",
        "freeze.py",
        "contract.md",
    ]
    return {n: sha((HERE / n).read_bytes()) for n in names}


def fixed():
    verify()
    freeze = json.loads(SNAPSHOT.read_text())
    if freeze["protected"] != protection():
        raise RuntimeError("changed Phase 2 contract or comparator")
    if freeze["workload"] != sha(pack([workload()])):
        raise RuntimeError("changed timing input")
    return freeze


def inputs(receipt):
    seed = (CACHE / receipt["cohort"] / "seed").read_bytes()
    return list(reserved(int.from_bytes(seed, "little")))


def run():
    verify()
    if SNAPSHOT.exists():
        raise RuntimeError("refusing to replace an existing freeze")
    CACHE.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(prefix="text-", dir=CACHE))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    receipt = {
        "version": 2,
        "cohort": folder.name,
        "reference": PIN,
        "protected": protection(),
        "workload": sha(pack([workload()])),
    }
    for group, cases in [("visible", list(visible())), ("reserved", inputs(receipt))]:
        first = None
        counts = {}
        for mode in MODES:
            binary = WORK / mode / "oracle"
            for i in range(2):
                rows, _ = replay(binary, cases)
                counts[f"{mode}-{i+1}"] = witnesses(cases, rows)
                if first is None:
                    first = rows
                compare(first, rows)
        if group == "visible":
            receipt["challenges"] = challenge(first)
        receipt[group] = {"passes": counts, "manifest": manifest(cases, first)}
        print(group, counts)
    verify()
    if receipt["protected"] != protection():
        raise RuntimeError("changed while running")
    SNAPSHOT.write_text(json.dumps(receipt, indent=2) + "\n")
    print(receipt["challenges"])


if __name__ == "__main__":
    run()
