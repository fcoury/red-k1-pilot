"""Build isolated native editors and compare with frozen terminal and disk observations."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "migration")]
from cases import public
from freeze import fixed, hidden, receipt, VISIBLE
from harness import challenge, compare, digest, replay
from terminal import ROOT, WORK
from phase65.validate import FLAGS, instrument, tools

MODES = [*FLAGS, "asan"]


def binary(mode):
    return WORK / mode / "red-k1"


def inputs():
    for path in (ROOT / "src").rglob("*"):
        if path.suffix in (".k1", ".c", ".h") and not any(p.startswith(".") for p in path.parts):
            yield path
    yield ROOT / "phase2/unicode.rs"
    yield ROOT / "native/unicode.rs"
    yield ROOT / "native/search.rs"
    yield ROOT / "scripts/build.sh"
    yield ROOT / "native/Cargo.toml"
    yield ROOT / "native/Cargo.lock"
    yield ROOT / "migration/phase65/validate.py"
    for path in HERE.iterdir():
        if path.is_file() and path.suffix in (".py", ".rs", ".c", ".json", ".jsonl", ".md"):
            yield path


def snapshot():
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sorted(inputs())}


def command(args, **kwargs):
    return subprocess.run(args, check=True, timeout=180, **kwargs)


def unicode_archive():
    target = WORK / "unicode"
    command(
        ["cargo", "build", "--locked", "--release", "--manifest-path", ROOT / "native/Cargo.toml"],
        cwd=ROOT,
        env=dict(os.environ, CARGO_TARGET_DIR=str(target)),
    )
    return target / "release/libredunicode.a"


def build(mode, archive):
    target = binary(mode)
    target.parent.mkdir(exist_ok=True, parents=True)
    log = target.parent / "build.log"
    with tempfile.TemporaryDirectory(dir=target.parent) as d:
        module = Path(d) / "src"
        for path in inputs():
            if path.is_relative_to(ROOT / "src"):
                dest = Path(d) / path.relative_to(ROOT)
                dest.parent.mkdir(exist_ok=True, parents=True)
                shutil.copy2(path, dest)
        library = module / "text/libs/libredunicode.a"
        library.parent.mkdir(exist_ok=True)
        shutil.copy2(archive, library)
        if mode == "asan":
            built = module / "checked"
            host = module / "libhost-asan.a"
            sources = sorted((module / "platform").glob("*.c"))
            command(
                [
                    "clang",
                    "-mmacosx-version-min=15.0",
                    "-O1",
                    "-fsanitize=address",
                    "-c",
                    *sources,
                ],
                cwd=module,
            )
            command(["ar", "rcs", host, *[path.stem + ".o" for path in sources]], cwd=module)
            info = instrument(module, library, built, host=host)
        else:
            with log.open("w") as stream:
                for action in ["test", "build"]:
                    command(
                        ["k1", action, ".", *FLAGS[mode], "--no-cache"],
                        cwd=module,
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                    )
            output = log.read_text()
            totals = re.findall(
                r"src (static )?test results: (\d+) passed, (\d+) failed(?:, (\d+) skipped)?",
                output,
            )
            if (
                len(totals) != 2
                or any(int(n) == 0 or int(e) or int(s or 0) for _, n, e, s in totals)
                or "Sanitizer" in output
                or "runtime error:" in output
            ):
                raise RuntimeError(output[-2000:])
            info = {"static" if tag else "native": int(n) for tag, n, _, _ in totals}
            built = module / ".k1-out/src"
        built.replace(target)
    print("built", mode, info, flush=True)
    return {**info, "sha256": digest(target.read_bytes())}


def port_test():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        test = Path(d) / "port-test"
        command(
            [
                "cc",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fsanitize=address,undefined",
                "-O1",
                ROOT / "src/platform/host.c",
                HERE / "host_test.c",
                "-o",
                test,
            ]
        )
        result = command([test], cwd=d, capture_output=True, text=True)
        if result.stderr or list(Path(d).glob(".red-k1-*")):
            raise RuntimeError(f"port test failed: {result.stderr}")
        return result.stdout.splitlines()


def check_group(data, base, group, cases):
    private = group == "reserved"
    expected = None if private else [json.loads(x) for x in VISIBLE.read_bytes().splitlines()]
    data[group] = {}
    for mode in MODES:
        rows = replay(binary(mode), cases, private)
        if not private:
            compare(expected, rows)
            if challenge(rows) != base["faults"]:
                raise ValueError("lost fault coverage")
        if receipt(cases, rows) != base[group]:
            raise ValueError(f"terminal or disk mismatch: {group} {mode}")
        counts = {
            "cases": len(cases),
            "states": sum(len(r["states"]) for r in rows),
            "failed": 0,
            "skipped": 0,
        }
        print(group, mode, counts, flush=True)
        data[group][mode] = counts


def verify_binaries(data):
    if snapshot() != data["sources"]:
        raise RuntimeError("source drift")
    for mode, entry in data["builds"].items():
        if digest(binary(mode).read_bytes()) != entry["sha256"]:
            raise RuntimeError(f"binary drift in {mode}")


def check(score):
    WORK.mkdir(parents=True, exist_ok=True)
    start = snapshot()
    base = fixed()
    current = tools()
    archive = unicode_archive()
    data = {
        "tools": current,
        "sources": start,
        "reference": base["source"],
        "unicode": digest(archive.read_bytes()),
        "port": port_test(),
        "builds": {m: build(m, archive) for m in MODES},
    }
    check_group(data, base, "public", list(public()))
    verify_binaries(data)
    if score:
        lock = WORK / ("used-" + base["cohort"] + ".json")
        if lock.exists() and json.loads(lock.read_bytes()) != start:
            raise RuntimeError("a revised implementation needs a fresh cohort")
        if not lock.exists():
            with lock.open("x") as f:
                json.dump(start, f)
        check_group(data, base, "reserved", hidden(base))
    if fixed() != base:
        raise RuntimeError("reference drift")
    verify_binaries(data)
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(data, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true", help="after independent review only")
    check(parser.parse_args().score)
