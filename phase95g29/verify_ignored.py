"""Drive K1 with the same visibility changes recorded by the original Red terminal."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_ignored import (
    HERE,
    ROOT,
    TRACE,
    public,
    WORK,
    hidden,
    challenge,
    receipts,
    encode,
    digest,
    compare,
    record,
)
from terminal import environment
from reference_ignored import fixed

sys.path.insert(0, str(ROOT / "phase95g28"))
from verify_visibility import host, snapshot as previous_snapshot, require


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE, ROOT / "examples/search-ignored")
            for p in sorted(folder.rglob("*"))
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
        },
    }


def verify(info):
    require(info["snapshot"] == snapshot(), "source drift")
    host.verify_builds(info["host"])


def check_version(exe):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        for flag in ("--version", "-V"):
            value = subprocess.run(
                [exe, flag],
                cwd=d,
                env=environment(Path(d)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=5,
                check=True,
            )
            require(value.stdout == b"Red K1 pilot (Phase 9.5G.29)\n", "incorrect phase label")
            require(not value.stderr, "unexpected version diagnostics")


def check(score):
    data = fixed()
    previous = json.loads((host.WORK / "public.json").read_bytes())
    info = dict(snapshot=snapshot(), host=previous)
    verify(info)
    # Later checkpoints replay the public journeys under their own version.
    if score:
        for mode in host.MODES:
            check_version(host.program(mode))
        print("Both version flags matched G.29 in every build", flush=True)
    expected = list(map(json.loads, TRACE.read_bytes().splitlines()))
    cases = list(public())
    require(
        receipts(cases, expected) == data["public"] and challenge(expected) == data["faults"],
        "reference drift",
    )
    for label in (["public", "reserved"] if score else ["public"]):
        if label == "reserved":
            verify(info)
            lock = WORK / ("scored-" + data["cohort"] + ".json")
            if lock.exists():
                require(json.loads(lock.read_bytes()) == info["snapshot"], "new cohort required")
            else:
                lock.write_bytes(encode(info["snapshot"]))
            cases = hidden(data)
        info[label] = {}
        for mode in host.MODES:
            try:
                with ThreadPoolExecutor(max_workers=3) as pool:
                    results = list(
                        pool.map(lambda c: record(host.program(mode), c, host.worker(mode)), cases)
                    )
                if label == "public":
                    compare(expected, results)
                require(data[label] == receipts(cases, results), "commitment mismatch")
            except Exception:
                if label == "reserved":
                    raise RuntimeError("private ignored-file comparison failed") from None
                raise
            info[label][mode] = dict(passed=len(results), failed=0, skipped=0)
            print(label, mode, info[label][mode], flush=True)
    verify(info)
    require(data == fixed(), "changed reference")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    check("--score" in sys.argv[1:])
