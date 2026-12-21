"""Coordinator-owned builds and comparisons. Omit --score for public checks."""

import argparse
import collections
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, ROOT, WORK, MODES, sha
from asan import hooks, instrument
from cases import visible
from freeze import SNAPSHOT, fixed, inputs
from harness import compare, challenge, invoke, manifest, replay, witnesses, words

sys.path.insert(0, str(ROOT / "migration"))
from layers import DRIVERS, layer_sources

SOURCE = DRIVERS / "text"
FLAGS = {"debug": ["--debug"], "release": ["--optimize"], "sanitize": ["--debug", "--sanitize"]}


def snapshot():
    contents = [
        *layer_sources(SOURCE.name),
        SOURCE / "README.md",
        *HERE.glob("*.py"),
        *HERE.glob("*.rs"),
        HERE / "contract.md",
        SNAPSHOT,
    ]
    return {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in sorted(contents)}


def build_k1(mode):
    dest = WORK / mode
    dest.mkdir(exist_ok=True, parents=True)
    library = WORK / ("release" if mode == "release" else "debug") / "libs/libredunicode.a"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        module = Path(d) / "text"
        (module / "libs").mkdir(parents=True)
        for file in layer_sources(SOURCE.name):
            shutil.copy2(file, module)
        shutil.copy2(library, module / "libs")
        log = dest / "k1.log"
        with log.open("w") as output:
            for action in ("test", "build"):
                process = subprocess.run(
                    ["k1", action, ".", *FLAGS[mode], "--no-cache"],
                    cwd=module,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    timeout=120,
                )
                if process.returncode:
                    raise RuntimeError(
                        f"{mode} {action} failed. See {log}\n{log.read_text()[-1200:]}"
                    )
        shutil.copy2(module / ".k1-out/text", dest / "text")
    report = log.read_text()
    tests = re.findall(
        r"text (static )?test results: (\d+) passed, (\d+) failed(?:, (\d+) skipped)?", report
    )
    if len(tests) != 2 or any(
        int(total) == 0 or int(failed) or int(skipped or 0) for _, total, failed, skipped in tests
    ):
        raise RuntimeError(f"{mode} tests missing or incomplete: {tests}")
    if "ERROR: AddressSanitizer" in report or "runtime error:" in report:
        raise RuntimeError(f"sanitizer diagnostic in {log}")
    counts = {"static" if static else "native": int(total) for static, total, _, _ in tests}
    print(mode, counts, flush=True)
    return {
        "sha256": sha((dest / "text").read_bytes()),
        "tests": counts,
        "bridge": sha(library.read_bytes()),
    }


def invalid_cases():
    # All intended to fail before completing even one record.
    return {
        "short_header": b"\x01\x00",
        "short_text": words([1, 1, 5]) + b"abc",
        "short_args": words([1, 1, 0, 2, 7]),
        "bad_operation": words([1, 9, 0, 0]),
        "odd_document": words([1, 2, 0, 1, 0]),
        "tab_overrun": words([1, 3, 0, 2, 4, 1]),
        "bad_viewport": words([1, 4, 0, 3, 1, 4097, 1]),
        "odd_hit": words([1, 4, 0, 4, 1, 1, 4, 0]),
        "bad_mode": words([1, 4, 0, 3, 9, 2, 4]),
        "bad_utf8": words([1, 1, 2]) + b"\xc0\x80" + words([1, 0]),
        "surrogate": words([1, 1, 3]) + b"\xed\xa0\x80" + words([1, 1]),
        "trailing": words([0, 0]),
        "over_count": words([4097]),
        "over_text": words([1, 1, 65537]) + b"x" * 65537 + words([0]),
        "over_args": words([1, 1, 0, 4097]) + words([0] * 4097),
    }


def reference(receipt, group, cases):
    first = None
    for mode in MODES:
        data, _ = replay(WORK / mode / "oracle", cases)
        if manifest(cases, data) != receipt[group]["manifest"]:
            raise RuntimeError(f"{group} {mode} no longer matches the frozen Rust baseline")
        if first is None:
            first = data
        compare(first, data)
    if group == "visible" and challenge(first) != receipt["challenges"]:
        raise RuntimeError("comparator challenge changed")
    return first


def verify_group(receipt, group, cases, info):
    expected = reference(receipt, group, cases)
    counts = collections.Counter(str(op) for _, op, *_ in cases)
    result = {"operations": dict(counts), "modes": {}}
    for mode in info["builds"]:
        try:
            actual, elapsed = replay(WORK / mode / "text", cases)
            compare(expected, actual)
            witnesses(cases, actual)
            verified = manifest(cases, actual)
            if verified != receipt[group]["manifest"]:
                raise ValueError("digest mismatch")
        except Exception:
            if group == "reserved":
                raise RuntimeError(f"private comparison failed in {mode}") from None
            raise
        result["modes"][mode] = {
            "passed": len(cases),
            "failed": 0,
            "skipped": 0,
            "seconds": elapsed,
            "digest": sha(json.dumps(verified, sort_keys=True).encode()),
        }
        print(group, mode, len(cases), "passed", flush=True)
    info[group] = result


def verify_candidate(score):
    receipt = fixed()
    start = snapshot()
    info = {"sources": start, "builds": {}, "invalid": {}, "reference": receipt["reference"]}
    os.environ.pop("NO_COLOR", None)
    os.environ["UBSAN_OPTIONS"] = "halt_on_error=1"
    home = Path(os.environ.get("K1_HOME", "/opt/homebrew/share/k1/v2026.12.02"))
    info["tools"] = {
        "k1_sha256": sha((home / "bin/k1").read_bytes()),
        "rust": subprocess.check_output(["rustc", "-Vv"], text=True).strip(),
        "python": sys.version.split()[0],
        "sdk": subprocess.check_output(["xcrun", "--show-sdk-version"], text=True).strip(),
        "lock_sha256": sha((ROOT / "reference/Cargo.lock").read_bytes()),
    }
    baseline = json.loads((ROOT / "reports/phase-0.json").read_text())["tools"]
    if any(value != baseline[key] for key, value in info["tools"].items()):
        raise RuntimeError("toolchain changed since the pinned baseline")
    info["oracles"] = {mode: sha((WORK / mode / "oracle").read_bytes()) for mode in MODES}
    for mode in FLAGS:
        info["builds"][mode] = build_k1(mode)
    info["builds"]["sanitize"]["hooks"] = hooks(WORK / "sanitize/text")
    info["builds"]["asan"] = instrument()
    verify_group(receipt, "visible", list(visible()), info)
    for mode in info["builds"]:
        passed = []
        for name, wire in invalid_cases().items():
            try:
                output, _ = invoke(WORK / mode / "text", wire, valid=False)
                if len(output) > 4:
                    raise ValueError("failed operation returned a success record")
            except Exception as e:
                raise RuntimeError(f"invalid input {mode}/{name}: {e}") from e
            passed.append(name)
        info["invalid"][mode] = passed
        print(mode, len(passed), "malformed requests rejected", flush=True)
    if score:
        verify_group(receipt, "reserved", inputs(receipt), info)
    if start != snapshot() or receipt != fixed():
        raise RuntimeError("inputs changed during verification")
    for mode in info["builds"]:
        if sha((WORK / mode / "text").read_bytes()) != info["builds"][mode]["sha256"]:
            raise RuntimeError("binary changed during verification")
    (WORK / ("verified.json" if score else "visible.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true", help="coordinator only after final freeze")
    verify_candidate(parser.parse_args().score)
