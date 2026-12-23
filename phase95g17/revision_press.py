"""Keep the original comparison unchanged and reserve fresh inputs for the inventory correction."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_press as original

BASE = original.HERE / "baseline-v2.json"


def protected():
    return {
        p.name: original.digest(p.read_bytes())
        for p in (Path(__file__), original.BASE, original.TRACE)
    }


def fixed():
    previous = original.fixed()
    data = json.loads(BASE.read_bytes())
    if data["files"] != protected() or data["cohort"] == previous["cohort"]:
        raise RuntimeError("changed comparison or reused cohort")
    return dict(previous, cohort=data["cohort"], reserved=data["reserved"])


def freeze():
    if BASE.exists():
        raise RuntimeError("refusing to overwrite the second cohort")
    previous = original.fixed()
    files = protected()
    folder = Path(tempfile.mkdtemp(dir=original.STORE, prefix="press-v2-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, files=files)
    cases = original.hidden(data)
    first = None
    for profile in original.PROFILES:
        for run in (1, 2):
            try:
                with ThreadPoolExecutor(max_workers=3) as pool:
                    rows = list(
                        pool.map(lambda c: original.record(original.red(profile), c), cases)
                    )
                if first is None:
                    first = rows
                original.compare(first, rows)
            except Exception:
                raise RuntimeError("private reference failure") from None
            print("reserved", profile, run, len(rows), flush=True)
    data["reserved"] = original.receipts(cases, first)
    if previous != original.fixed() or files != protected():
        raise RuntimeError("changed reference")
    if previous["reserved"] == data["reserved"]:
        raise RuntimeError("duplicate reserved cases")
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
