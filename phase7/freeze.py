"""Coordinator-only, immutable comparison receipts from both real Red binaries."""

import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases import public, variations
from terminal import HERE, ROOT, WORK, RED
from harness import challenge, compare, digest, encode, replay

CACHE = Path.home() / ".cache/red-k1-pilot"
BASE = HERE / "baseline.json"
VISIBLE = HERE / "visible.jsonl"


def verify():
    head = subprocess.check_output(
        ["git", "-C", ROOT / "reference", "rev-parse", "HEAD"], text=True
    ).strip()
    if head != "705bf1bd203f49d99aeedd9468bad19a1ffa54bd" or subprocess.check_output(
        ["git", "-C", ROOT / "reference", "status", "--porcelain"]
    ):
        raise RuntimeError("Red checkout changed")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "specification/protected.sha256"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    return head


def protected():
    return {
        f: digest((HERE / f).read_bytes())
        for f in ("contract.md", "cases.py", "harness.py", "terminal.py", "freeze.py")
    }


def fixed():
    data = json.loads(BASE.read_bytes())
    if (
        data["source"] != verify()
        or data["inputs"] != protected()
        or digest(VISIBLE.read_bytes()) != data["trace"]
    ):
        raise RuntimeError("Phase 7 reference drift")
    return data


def hidden(data):
    seed = (CACHE / data["cohort"] / "seed").read_bytes()
    return list(variations(int.from_bytes(seed, "little"), 12))


def receipt(cases, rows):
    return [
        dict(
            id=c["name"], input=digest(encode(c)), output=digest(encode(r)), states=len(r["states"])
        )
        for c, r in zip(cases, rows, strict=True)
    ]


def main():
    if BASE.exists() or VISIBLE.exists():
        raise ValueError("version a new baseline")
    CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
    WORK.mkdir(parents=True, exist_ok=True)
    private = Path(tempfile.mkdtemp(dir=CACHE, prefix="terminal-"))
    (private / "seed").write_bytes(secrets.token_bytes(32))
    data = {"source": verify(), "inputs": protected(), "cohort": private.name}
    hashes = json.loads((ROOT / "reports/phase-0.json").read_bytes())["binaries"]
    for name, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for profile in ("release", "debug"):
            binary = RED / profile / "red"
            if digest(binary.read_bytes()) != hashes[f"{profile}/red"]:
                raise ValueError("Red binary changed")
            for i in range(2):
                try:
                    rows = replay(binary, cases, name == "reserved")
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if name == "reserved":
                        raise RuntimeError("reserved baseline mismatch") from None
                    raise
                print(
                    name,
                    profile,
                    i + 1,
                    len(cases),
                    sum(len(r["states"]) for r in rows),
                    flush=True,
                )
        data[name] = receipt(cases, first)
        if name == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(r) + b"\n" for r in first)
    if data["inputs"] != protected() or data["source"] != verify():
        raise RuntimeError("source drift")
    data["trace"] = digest(trace)
    VISIBLE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
