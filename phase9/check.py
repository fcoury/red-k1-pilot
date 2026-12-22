"""Verify native builds, replay visible terminal cases and score a locked cohort."""

import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK
from cases import public
from freeze import TRACE, fixed, hidden, receipts
from harness import encode, digest, challenge, compare
from terminal_checks import batch

MODES = ("debug", "release", "sanitize", "asan")


def snapshot():
    files = set()
    for directory in ("src", "native", "phase9"):
        for p in (ROOT / directory).rglob("*"):
            rel = p.relative_to(ROOT)
            if any(x.startswith(".") or x == "target" for x in rel.parts):
                continue
            if p.is_file() and p.suffix in {
                ".k1",
                ".c",
                ".rs",
                ".lock",
                ".toml",
                ".lua",
                ".py",
                ".json",
                ".jsonl",
                ".hk",
            }:
                files.add(rel)
    for file in (
        "scripts/build.sh",
        "scripts/build-plugins.sh",
        "phase2/unicode.rs",
        "phase7/check.py",
        "phase8/terminal.py",
        "migration/phase65/validate.py",
    ):
        files.add(Path(file))
    return {str(p): digest((ROOT / p).read_bytes()) for p in sorted(files)}


def program(mode):
    return WORK / mode / "red-k1"


def worker(mode):
    return WORK / ("debug" if mode == "debug" else "release") / "red-k1-plugins"


def assemble():
    prior = ROOT / ".work/phase7"
    native = json.loads((prior / "public.json").read_bytes())
    if any(digest((ROOT / p).read_bytes()) != sha for p, sha in native["sources"].items()):
        raise ValueError("rebuild the editor using phase7/check.py")
    for m in MODES:
        dest = program(m)
        dest.parent.mkdir(exist_ok=True)
        temp = dest.with_suffix(".new")
        shutil.copy2(prior / m / "red-k1", temp)
        temp.replace(dest)
    info = dict(
        sources=snapshot(),
        builds=native["builds"],
        workers=json.loads((WORK / "workers.json").read_bytes()),
    )
    verify_builds(info)
    return info


def verify_builds(info):
    if info["sources"] != snapshot():
        raise ValueError("source drift")
    for mode in MODES:
        if digest(program(mode).read_bytes()) != info["builds"][mode]["sha256"]:
            raise ValueError("editor drift")
        if digest(worker(mode).read_bytes()) != info["workers"][worker(mode).parent.name]:
            raise ValueError("VM worker drift")
    for path, h in info["workers"]["sources"].items():
        if info["sources"][path] != h:
            raise ValueError("VM source changed")


def check(score):
    data = fixed()
    info = assemble()
    info["reference"] = data["source"]
    visible = list(public())
    expected = list(map(json.loads, TRACE.read_bytes().splitlines()))
    if data["public"] != receipts(visible, expected) or data["faults"] != challenge(expected):
        raise ValueError("changed comparisons")
    for label in (["public", "reserved"] if score else ["public"]):
        cases = visible
        if label == "reserved":
            verify_builds(info)
            lock = WORK / ("scored-" + data["cohort"] + ".json")
            if lock.exists() and json.loads(lock.read_bytes()) != info["sources"]:
                raise RuntimeError("fresh cohort required")
            if not lock.exists():
                lock.write_bytes(encode(info["sources"]))
            cases = hidden(data)
        info[label] = {}
        for mode in MODES:
            try:
                actual = batch(program(mode), worker(mode), cases)
                if label == "public":
                    compare(expected, actual)
                if receipts(cases, actual) != data[label]:
                    raise ValueError("commitment mismatch")
            except Exception:
                if label == "reserved":
                    raise RuntimeError("private case failed") from None
                raise
            result = dict(
                cases=len(actual), steps=sum(len(x[1]) for x in actual), failed=0, skipped=0
            )
            info[label][mode] = result
            print(label, mode, result, flush=True)
    verify_builds(info)
    if data != fixed():
        raise ValueError("reference drift")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    check("--score" in sys.argv[1:])
