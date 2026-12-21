"""Create a new receipt without replacing either earlier frozen contract."""

import json
from pathlib import Path
import secrets
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
phase = int(sys.argv[1])
if phase not in (5, 6):
    raise SystemExit("expected 5 or 6")
sys.path[:0] = [str(ROOT / f"phase{phase}"), str(HERE)]
from freeze import fixed, oracle, hidden, STORE
from cases import variations
from harness import compare, replay, commitments, sha
from trials import corrections, reserved


def main():
    receipt = fixed()
    dest = HERE / f"phase{phase}.json"
    if dest.exists():
        raise RuntimeError("already frozen")
    private = Path(tempfile.mkdtemp(dir=STORE, prefix=f"p65-{phase}-"))
    seed = secrets.token_bytes(32)
    (private / "seed").write_bytes(seed)
    inputs = [
        ("corrections", list(corrections(phase))),
        ("fresh", list(reserved(phase, int.from_bytes(seed, "little"), variations))),
    ]
    protected = [ROOT / f"phase{phase}" / name for name in ("baseline.json", "regressions.py")]
    protected += [HERE / name for name in ("contract.md", "trials.py", "freeze.py")]
    if phase == 5:
        protected.append(ROOT / "phase5/review.json")
    data = {
        "source": receipt["source"],
        "cohort": private.name,
        "protected": {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in protected},
    }
    for group, cases in inputs:
        original = None
        for mode in ["debug", "release"]:
            binary = oracle(mode)
            if sha(binary.read_bytes()) != receipt["oracles"][mode]:
                raise ValueError("unexpected reference build")
            for repeat in [1, 2]:
                try:
                    rows = replay(binary, cases, True) if phase == 5 else replay(binary, cases)
                    if original is None:
                        original = rows
                    compare(original, rows)
                except Exception:
                    if group == "fresh":
                        raise RuntimeError("private reference failed") from None
                    raise
                print(
                    phase, group, mode, repeat, len(cases), sum(len(x) for _, x in rows), flush=True
                )
        data[group] = commitments(cases, original)
    if fixed() != receipt:
        raise ValueError("source drift")
    dest.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
