"""Use the existing G.3 and G.24 contracts for one additional startup journey."""

from concurrent.futures import ThreadPoolExecutor
import json
import sys
from restore_panel import (
    HERE,
    ROOT,
    WORK,
    STORE,
    PROFILES,
    session,
    panel,
    public,
    variants,
    red,
    record,
    digest,
    encode,
    compare,
    receipts,
)

BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def guard():
    session.fixed()
    panel.fixed()
    return {
        p.name: digest(p.read_bytes())
        for p in (HERE / "restore_panel.py", HERE / "contract.md", HERE / "check.py")
    }


def reserved(data):
    seed = (STORE / data["cohort"] / "seed").read_bytes()
    assert digest(seed) == data["seed"]
    return variants(int.from_bytes(seed, "little"))


def run(exe, vm, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(exe, c, vm), cases))


def challenge(data):
    bad = [data[:-1], data[::-1], data + [data[0]]]
    for key, value in (
        ("panel", False),
        ("rows", ["wrong"]),
        ("cursor", "2:1"),
        ("dirty", True),
        ("mode", "INSERT"),
    ):
        bad.append([dict(data[0], **{key: value}), *data[1:]])
    for probe in bad:
        try:
            compare(data, probe)
        except ValueError:
            continue
        raise ValueError("accepted changed observation")
    return len(bad)


def freeze():
    assert not BASE.exists() and not TRACE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort").read_text(),
        seed="6bc6285671789ab14791d91c016123505d6d5cc23b5e27cb48e6974f6f989a4d",
    )
    for label, cases in (("public", public()), ("reserved", reserved(data))):
        first = None
        for profile in PROFILES:
            for _ in range(2):
                actual = run(red(profile), None, cases)
                if first is None:
                    first = actual
                compare(first, actual)
            print(label, profile, len(cases), "twice", flush=True)
        if label == "public":
            assert not record(red("release"), cases[0], mutant=True)["panel"]
            data["faults"] = challenge(first)
            trace = b"".join(encode(v) + b"\n" for v in first)
            data["trace"] = digest(trace)
        data[label] = receipts(cases, first)
    assert guard() == data["inputs"]
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")


def fixed():
    data = json.loads(BASE.read_bytes())
    rows = list(map(json.loads, TRACE.read_bytes().splitlines()))
    assert guard() == data["inputs"] and digest(TRACE.read_bytes()) == data["trace"]
    assert challenge(rows) == data["faults"] and receipts(public(), rows) == data["public"]
    return data


def check(score):
    sys.path.insert(0, str(ROOT / "phase95g30"))
    from verify_combined import host, snapshot

    data = fixed()
    builds = json.loads((host.WORK / "public.json").read_bytes())
    host.verify_builds(builds)

    def fingerprint():
        return digest(
            encode(
                {
                    **snapshot(),
                    **{
                        str(p.relative_to(ROOT)): digest(p.read_bytes())
                        for p in HERE.iterdir()
                        if p.is_file()
                    },
                }
            )
        )

    start = fingerprint()
    result = dict(inputs=start)
    for label in (["public", "reserved"] if score else ["public"]):
        if label == "reserved":
            lock = WORK / ("scored-" + data["cohort"])
            if lock.exists():
                assert lock.read_text() == start
            else:
                lock.write_text(start)
        cases = public() if label == "public" else reserved(data)
        result[label] = {}
        for mode in host.MODES:
            actual = run(host.program(mode), host.worker(mode), cases)
            if label == "public":
                compare(list(map(json.loads, TRACE.read_bytes().splitlines())), actual)
            assert receipts(cases, actual) == data[label], (label, mode)
            result[label][mode] = len(actual)
            print(label, mode, len(actual), "passed", flush=True)
    host.verify_builds(builds)
    assert start == fingerprint() and fixed() == data
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(result, indent=2) + "\n"
    )


if __name__ == "__main__":
    if "--freeze" in sys.argv:
        freeze()
    else:
        check("--score" in sys.argv)
