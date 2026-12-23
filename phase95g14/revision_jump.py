"""Keep narrow click comparisons within the established 48-cell editor minimum."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_jump as original
from reference_jump import (
    HERE,
    WORK,
    STORE,
    PROFILES,
    red,
    hidden,
    challenge,
    receipts,
    record,
    encode,
    compare,
    digest,
)

BASE = HERE / "baseline-v2.json"
TRACE = HERE / "visible-v2.jsonl"


def protected():
    original.fixed()
    paths = [original.BASE, original.TRACE, Path(__file__)]
    return dict(
        previous=original.protected(), extra={p.name: digest(p.read_bytes()) for p in paths}
    )


def public():
    for c in original.public():
        if c["name"] in ("marker", "narrow"):
            yield dict(c, width=49)
        else:
            yield c


def fixed():
    d = json.loads(BASE.read_bytes())
    if d["protected"] != protected() or d["trace"] != digest(TRACE.read_bytes()):
        raise RuntimeError("reference drift")
    return d


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("already frozen")
    WORK.mkdir(parents=True, exist_ok=True)
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="clicks-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for profile in PROFILES:
            for trial in (1, 2):
                try:
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        results = list(pool.map(lambda c: record(red(profile), c), cases))
                    if first is None:
                        first = results
                    compare(first, results)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private reference failure") from None
                    raise
                print(label, profile, trial, len(results), flush=True)
            if label == "public":
                bad = record(red(profile), cases[0], mutant=True)
                if bad["frames"][0]["position"] == first[0]["frames"][0]["position"]:
                    raise ValueError("missed range mutation")
        if label == "public":
            before = original.fixed()["public"]
            same = [r for r in before if r["name"] not in {"marker", "narrow"}]
            if same != [r for r in receipts(cases, first) if r["name"] not in {"marker", "narrow"}]:
                raise RuntimeError("an unaffected observation changed")
            data["unchanged"] = len(same)
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
            for row in first:
                print(row["name"], row["column"], row["frames"][0]["position"], flush=True)
        data[label] = receipts(cases, first)
    if protected() != data["protected"]:
        raise RuntimeError("reference changed")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
