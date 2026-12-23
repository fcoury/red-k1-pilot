"""Renew reserved panel projects after correcting short picker layouts."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_panel as reference
from reference_panel import WORK, PROFILES, red, record, receipts, hidden, compare, digest

BASE = Path(__file__).with_name("baseline-v2.json")
SEED = "cf8a4b2192d759059d49099ea01852ee65e06761d523326b59d5678534a9e2c5"


def fixed():
    original = reference.fixed()
    fresh = json.loads(BASE.read_bytes())
    if (
        fresh["source"] != digest(reference.BASE.read_bytes())
        or fresh["seed"] != SEED
        or fresh["cohort"] == original["cohort"]
    ):
        raise ValueError("panel reference changed")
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
                raise RuntimeError("private panel reference mismatch") from None
            print("reserved v2", mode, trial, len(results), flush=True)
    data["reserved"] = receipts(cases, first)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
