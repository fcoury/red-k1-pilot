"""Version 2 keeps the malformed UTF-16 witness separate from input parity.

Preserve all v1 artifacts and compare every unaffected outcome. The guest
only sorts by character, so Red accepts a low-surrogate offset that the
contract explicitly requires the host to reject. Exercise both outcomes.
"""

from pathlib import Path
import json
import secrets
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_hints as original
from cases_hints import hint, case

BASE = original.HERE / "baseline-v2.json"
TRACE = original.HERE / "visible-v2.jsonl"


def malformed():
    return next(c for c in original.public() if c["name"] == "unicode")


def public():
    for c in original.public():
        if c["name"] != "unicode":
            yield c
            continue
        # The emoji spans UTF-16 offsets [3,5). Place a hint before and
        # after it, then verify that equal-looking byte offsets sort later.
        for offset in (3, 5, 7):
            yield case(
                f"unicode-{offset}", [hint(": 🌐", 0, 6), hint("é", 0, offset)], doc="// 😀 abcd\n"
            )


def protected():
    original.fixed()
    paths = [Path(__file__), original.BASE, original.TRACE]
    return dict(
        v1=original.protected(), files={p.name: original.digest(p.read_bytes()) for p in paths}
    )


def fixed():
    data = json.loads(BASE.read_bytes())
    if data["protected"] != protected() or data["trace"] != original.digest(TRACE.read_bytes()):
        raise RuntimeError("revised reference drift")
    return data


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("refusing to overwrite v2")
    old = original.fixed()
    before = protected()
    folder = Path(tempfile.mkdtemp(dir=original.STORE, prefix="inlay-v2-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=before)
    for label, cases in [("public", list(public())), ("reserved", original.hidden(data))]:
        first = None
        for profile in original.PROFILES:
            for run in (1, 2):
                try:
                    rows = original.original(profile, cases)
                    if first is None:
                        first = rows
                    original.compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("reserved Rust reference failure") from None
                    raise
                print(label, profile, run, len(rows), flush=True)
            if label == "public":
                bad = original.record(original.red(profile), cases[0], mutant=True)
                if original.encode(bad) == original.encode(first[0]):
                    raise ValueError("guest mutation escaped")
        data[label] = original.receipts(cases, first)
        if label == "public":
            same = [x for x in old[label] if x["name"] != "unicode"]
            if same != [x for x in data[label] if not x["name"].startswith("unicode-")]:
                raise ValueError("v1 outcomes changed")
            data["unchanged"] = len(same)
            data["faults"] = original.challenge(first)
            trace = b"".join(original.encode(r) + b"\n" for r in first)
            data["trace"] = original.digest(trace)
    if before != protected():
        raise RuntimeError("changed inputs")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
