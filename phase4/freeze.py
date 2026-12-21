"""Freeze only after two independent executions per Rust profile agree with Python."""

import json
from pathlib import Path
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, PIN, PROFILES, oracle, verify
from cases import visible, seeded, typing_workload, replay_workload
from model import model
from harness import compare, replay, commitment, challenge, sha, pack

STORE = Path.home() / ".cache/red-k1-pilot"
BASELINE = HERE / "baseline.json"


def files():
    names = [
        "contract.md",
        "build.py",
        "cases.py",
        "harness.py",
        "model.py",
        "oracle.rs",
        "freeze.py",
    ]
    return {name: sha((HERE / name).read_bytes()) for name in names}


def hidden(receipt):
    private = STORE / receipt["cohort"] / "seeds"
    seeds = json.loads(private.read_bytes())
    return [(f"H{i:02}", seeded(seed)) for i, seed in enumerate(seeds)]


def fixed():
    verify()
    reference = json.loads(BASELINE.read_text())
    if reference["protected"] != files() or reference["source"] != PIN:
        raise RuntimeError("frozen inputs changed")
    if any(
        reference[name]["input"] != sha(pack(gen(), 1))
        for name, gen in (("typing", typing_workload), ("replay", replay_workload))
    ):
        raise RuntimeError("workload changed")
    return reference


def original(name, steps, mode=0):
    expected = model(steps, mode)
    for profile in PROFILES:
        for trial in (1, 2):
            try:
                compare(expected, replay(oracle(profile), steps, mode)[0])
            except Exception as error:
                if name.startswith("H"):
                    raise RuntimeError(f"private {name} reference discrepancy") from None
                raise RuntimeError(f"{profile} pass {trial} {name}: {error}") from error
    return commitment(name, steps, expected, mode)


def freeze():
    verify()
    if BASELINE.exists():
        raise RuntimeError("baseline already exists")
    STORE.mkdir(exist_ok=True, mode=0o700, parents=True)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="history-"))
    (folder / "seeds").write_text(json.dumps([secrets.randbits(128) for _ in range(18)]))
    receipt = {
        "source": PIN,
        "protected": files(),
        "cohort": folder.name,
        "oracles": {m: sha(oracle(m).read_bytes()) for m in PROFILES},
        "passes_per_mode": 2,
    }
    public = list(visible())
    receipt["challenges"] = challenge(oracle("debug"), public)
    print(receipt["challenges"], flush=True)
    for group, cases in [("visible", public), ("reserved", hidden(receipt))]:
        rows = []
        for name, steps in cases:
            rows.append(original(name, steps))
            if len(rows) % 10 == 0:
                print(group, len(rows), flush=True)
        if len(set(r["id"] for r in rows)) != len(rows):
            raise ValueError("duplicate histories")
        receipt[group] = rows
        print(group, len(rows), sum(r["steps"] for r in rows), "steps per pass", flush=True)
    receipt["typing"] = original("typing", typing_workload(), 1)
    receipt["replay"] = original("replay", replay_workload(), 1)
    verify()
    if files() != receipt["protected"]:
        raise RuntimeError("source drift")
    BASELINE.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    freeze()
