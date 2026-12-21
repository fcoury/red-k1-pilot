"""Coordinator-only reserve. Publish commitments, never the private input or output."""

import argparse
import json
import random
import secrets
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import MODES, ROOT, check_source, digest
from cases import CHUNK, encode, key, send
from compare import canonical, compare, equal
from run import execute, manifest

RECEIPT = ROOT / "specification/held-out.json"
STORE = Path.home() / ".cache/red-k1-pilot"


def reserve():
    if RECEIPT.exists():
        raise RuntimeError("this cohort is already sealed")
    STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="cohort-"))
    rng = random.Random(secrets.randbits(256))
    cases = []
    for i in range(6):
        # Generate mixed-width text without using the translator's examples.
        tokens = ("A", "z", "漢", "🌱", "e\u0301", "è", "\r", "\n", "\r\n", "👨‍👧")
        body = "".join(rng.choices(tokens, k=rng.randrange(8, 48)))
        if i >= 3:
            body = ("b" * 63 + "\n") * (CHUNK // 64 - 1) + "m" * rng.randint(56, 63) + body
        cases.append([f"H{i + 1:02}", [key("i"), send(body)]])
    (folder / "inputs.json").write_bytes(encode(cases))
    return folder, cases


def run(create):
    check_source()
    if create:
        folder, cases = reserve()
        expected = None
    else:
        receipt = json.loads(RECEIPT.read_text())
        folder = STORE / receipt["cohort"]
        cases = json.loads((folder / "inputs.json").read_bytes())
        expected = json.loads((folder / "expected.json").read_bytes())
        equal(receipt["inputs"], manifest(cases), "held-out input commitments")
        equal(receipt["expected_sha256"], digest(encode(expected)), "held-out reference")
    for mode in MODES:
        for iteration in (1, 2):
            results = []
            for name, actions in cases:
                try:
                    row, _ = execute(mode, name, actions)
                except Exception as exc:
                    (folder / "failure.txt").write_text(f"{name}: {exc}")
                    raise RuntimeError(f"inspect private observation for {name}") from None
                results.append(
                    dict(canonical(row), directory="/fixture", fixture="/fixture/fixture.txt")
                )
            if expected is None:
                expected = results
            try:
                compare(expected, results)
            except ValueError as exc:
                (folder / "failure.txt").write_text(str(exc))
                raise RuntimeError("private reference mismatch") from None
            print(f"{mode}-{iteration}: {len(results)} reserved cases matched", flush=True)
    check_source()
    if create:
        (folder / "expected.json").write_bytes(encode(expected))
        receipt = {
            "cohort": folder.name,
            "inputs": manifest(cases),
            "expected_sha256": digest(encode(expected)),
        }
        RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reserve", action="store_true", help="create a fresh local cohort once")
    run(parser.parse_args().reserve)
