"""Renew only the reserved cohort after correcting the inherited dialog runner."""

from pathlib import Path
import json
import secrets
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reference_e as ref

RECEIPT = ref.HERE / "reserved-v2.json"


def fixed():
    original = ref.fixed()
    data = json.loads(RECEIPT.read_bytes())
    if (
        data["baseline"] != ref.digest(ref.BASE.read_bytes())
        or data["cohort"] == original["cohort"]
    ):
        raise RuntimeError("changed baseline or reused service cohort")
    if len(data["reserved"]) != len(original["reserved"]):
        raise RuntimeError("reserved cohort size changed")
    return {**original, "cohort": data["cohort"], "reserved": data["reserved"]}


def renew():
    if RECEIPT.exists():
        raise RuntimeError("refusing to replace a frozen cohort")
    original = ref.fixed()
    directory = Path(tempfile.mkdtemp(dir=ref.STORE, prefix="services-recheck-"))
    (directory / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(baseline=ref.digest(ref.BASE.read_bytes()), cohort=directory.name)
    cases = ref.hidden(data)
    expected = None
    for profile in ref.PROFILES:
        for repeat in (1, 2):
            try:
                rows = [ref.observe(profile, c) for c in cases]
                if expected is None:
                    expected = rows
                ref.compare(expected, rows)
            except Exception:
                raise RuntimeError("private service reference failed") from None
            print(profile, repeat, len(rows), flush=True)
    data["reserved"] = ref.receipts(cases, expected)
    if ref.fixed() != original or data["reserved"] == original["reserved"]:
        raise RuntimeError("reference drift or identical cohort")
    with RECEIPT.open("x") as f:
        f.write(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    renew()
