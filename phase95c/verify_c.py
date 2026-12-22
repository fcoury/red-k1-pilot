"""Exercise real editor commands against the same packages as the Red CLI."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_c import (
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
    write_package,
)

sys.path.insert(0, str(ROOT / "phase95b"))
from verify_b import (
    host,
    snapshot as previous_snapshot,
    require,
    launch,
    start,
    expect,
    invoke,
    command,
    end,
    send,
    wait,
    rows,
)


def record(exe, worker, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        write_package(root / "pkg", c["files"])
        doc = root / "doc.md"
        doc.write_bytes(b"untouched\n")
        with launch(exe, root, ["--plugin-host", str(worker), doc.name]) as run:
            start(run)
            message = invoke(run, "plugin-load pkg")
            if message == "Plugin load failed":
                expect(run, "plugins", "No plugin commands")
                result = dict(name=c["name"], error=message)
            else:
                require(message.startswith("Loaded "), f"{c['name']}: {message}")
                owner = message.removeprefix("Loaded ")
                entries = invoke(run, "plugins").split()
                require(all(x.startswith(owner + "/") for x in entries), "wrong owner")
                answer = invoke(run, "plugin Check")
                if c["reload"]:
                    expect(run, "plugin-reload " + owner, message)
                    answer = invoke(run, "plugin Check")
                result = dict(
                    name=c["name"],
                    owner=owner,
                    commands=[x.split("/", 1)[1] for x in entries],
                    result=answer,
                )
            require("[+]" not in rows(run)[-2], "plugin changed document")
            end(run)
        require(doc.read_bytes() == b"untouched\n", "implicit document write")
        return result


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE, ROOT / "examples/packages")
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
                        pool.map(lambda c: record(host.program(mode), host.worker(mode), c), cases)
                    )
                if label == "public":
                    compare(expected, results)
                require(data[label] == receipts(cases, results), "commitment mismatch")
            except Exception:
                if label == "reserved":
                    raise RuntimeError("private package comparison failed") from None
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
