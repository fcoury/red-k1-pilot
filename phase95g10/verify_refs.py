"""Drive K1 with the same reference journeys recorded by the original Red terminal."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_refs import (
    HERE,
    ROOT,
    WORK,
    TRACE,
    public,
    hidden,
    challenge,
    fixed,
    receipts,
    encode,
    digest,
    compare,
    record as capture,
)

sys.path.insert(0, str(ROOT / "phase95g9"))
from verify_w import host, snapshot as previous_snapshot, require


def record(exe, case, worker):
    result = capture(exe, case, worker)
    # The contract excludes the terminal warning marker. Rust prints "! "
    # and the K1 plugin host uses "Warning: " for the same PrintWarning.
    if worker and result["error"]:
        require(result["error"].startswith("Warning: "), "missing warning marker")
        result["error"] = result["error"].removeprefix("Warning: ")
    return result


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE, ROOT / "examples/references")
            for p in sorted(folder.rglob("*"))
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
        },
    }


def verify(info):
    require(info["snapshot"] == snapshot(), "source drift")
    host.verify_builds(info["host"])


def check(score):
    data = fixed()
    previous = json.loads((host.WORK / "public.json").read_bytes())
    info = dict(snapshot=snapshot(), host=previous)
    verify(info)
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
                    raise RuntimeError("private reference comparison failed") from None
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
