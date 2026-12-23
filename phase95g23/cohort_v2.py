"""Renew only the reserved projects after the legacy worker compatibility repair."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_preview as reference
from reference_preview import WORK, PROFILES, red, record, receipts, hidden, compare, digest

BASE = Path(__file__).with_name("baseline-v2.json")
SEED = "5a6aff82ae49fa2b2df113ebddec649cfe5eec303862a57598cb9253297c4e12"


def fixed():
    original = reference.fixed()
    fresh = json.loads(BASE.read_bytes())
    if (
        fresh["source"] != digest(reference.BASE.read_bytes())
        or fresh["seed"] != SEED
        or fresh["cohort"] == original["cohort"]
    ):
        raise ValueError("preview reference changed")
    return dict(original, cohort=fresh["cohort"], seed=fresh["seed"], reserved=fresh["reserved"])


def freeze():
    if BASE.exists():
        raise ValueError("already frozen")
    reference.fixed()
    data = dict(
        source=digest(reference.BASE.read_bytes()),
        cohort=(WORK / "cohort-v2").read_text(),
        seed=SEED,
    )
    cases = hidden(data)
    first = None
    for mode in PROFILES:
        for trial in (1, 2):
            try:
                with ThreadPoolExecutor(max_workers=4) as pool:
                    results = list(pool.map(lambda c: record(red(mode), c), cases))
                if first is None:
                    first = results
                compare(first, results)
            except Exception:
                raise RuntimeError("private preview reference mismatch") from None
            print("reserved v2", mode, trial, len(results), flush=True)
    data["reserved"] = receipts(cases, first)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
