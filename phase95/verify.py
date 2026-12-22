"""Compare the real CLI fixture with the same scripts driving the K1 terminal."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baseline import (
    HERE,
    ROOT,
    WORK,
    TRACE,
    compare,
    digest,
    encode,
    fixed,
    hidden,
    public,
    receipts,
    challenge,
)
from fixtures import PROBE, TEMPLATE

sys.path.insert(0, str(ROOT / "phase9"))
import check as host
from terminal_checks import launch, start, command, invoke, end, send, wait
from terminal import rows


def require(test, message):
    if not test:
        raise ValueError(message)


def flags(worker, *grants):
    args = ["--plugin-host", str(worker)]
    for grant in grants:
        args.extend(["--grant-documents", grant])
    return args


def record(program, worker, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        doc = root / "doc.md"
        original = c["text"].encode()
        doc.write_bytes(original)
        (root / "edit.lua").write_text(c["source"])
        (root / "version.lua").write_text(PROBE)
        args = flags(worker, "version/Inspect", *("edit/" + name for name in c["commands"]))
        with launch(program, root, [*args, doc.name]) as run:
            start(run)
            for owner in ("edit", "version"):
                result = invoke(run, "plugin-load " + owner + ".lua")
                require(result == "Loaded " + owner, f"{owner}: {result}")
            for name in c["commands"]:
                notice = invoke(run, "plugin " + name)
                require(doc.read_bytes() == original, "implicit save")
            dirty = "[+]" in rows(run)[-2]
            revision = invoke(run, "plugin Inspect")
            require(revision.startswith("revision "), f"revision probe: {revision}")
            if c["source"] == TEMPLATE.read_text():
                require(notice == "Document updated", f"template failed: {notice}")
                notice = None
            end(run, "wq")
        raw = doc.read_bytes()
        require(dirty == (raw != original), f"incorrect dirty state for {c['name']}")
        return dict(
            name=c["name"], text=raw.decode(), revision=int(revision.split()[1]), result=notice
        )


def snapshot():
    return {
        **host.snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for p in sorted(HERE.iterdir())
            if p.suffix in (".py", ".json", ".jsonl", ".md", ".lua")
        },
    }


def verify(info):
    require(info["snapshot"] == snapshot(), "candidate source changed")
    host.verify_builds(info["host"])


def checked():
    info = json.loads((host.WORK / "public.json").read_bytes())
    host.verify_builds(info)
    return dict(snapshot=snapshot(), host=info)


def score(reserved):
    data = fixed()
    info = checked()
    expected = [json.loads(line) for line in TRACE.read_bytes().splitlines()]
    visible = list(public())
    require(
        challenge(expected) == data["rejected"] and receipts(visible, expected) == data["public"],
        "reference drift",
    )
    for label in (["public", "reserved"] if reserved else ["public"]):
        cases = visible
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
                require(receipts(cases, results) == data[label], "commitment mismatch")
            except Exception:
                if label == "reserved":
                    raise RuntimeError("private document comparison failed") from None
                raise
            info[label][mode] = dict(passed=len(results), failed=0, skipped=0)
            print(label, mode, info[label][mode], flush=True)
    verify(info)
    require(data == fixed(), "changed comparison inputs")
    (WORK / ("verified.json" if reserved else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    score("--score" in sys.argv[1:])
