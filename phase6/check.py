"""Build a clean standalone K1 module and compare complete frames against Rust."""

import argparse
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, ROOT, WORK, PROFILES
from cases import public
from freeze import fixed, hidden, oracle
from regressions import review
from harness import (
    WORD,
    sha,
    start,
    read_frame,
    resize,
    normalized,
    compare,
    challenge,
    pack,
    invoke,
    replay,
    commitments,
    witnesses,
)

SOURCE = ROOT / "candidate/screen"
K1_HOME = Path(os.environ.get("K1_HOME", "/opt/homebrew/share/k1/v2026.12.02"))
FLAGS = {"debug": ["--debug"], "release": ["--optimize"], "sanitize": ["--debug", "--sanitize"]}


def snapshot():
    paths = [
        *SOURCE.glob("*.k1"),
        SOURCE / "README.md",
        *HERE.glob("*.py"),
        *HERE.glob("*.rs"),
        HERE / "baseline.json",
        HERE / "contract.md",
    ]
    return {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in sorted(paths)}


def executable(mode):
    return WORK / mode / "screen"


def instrument(module, target):
    # As in Phase 2 the stock K1 sanitizer flag only linked the runtime.
    # Mark all emitted functions and audit the final load and store hooks.
    subprocess.run(
        ["k1", "build", ".", "--emit-llvm", "--no-cache"], cwd=module, check=True, timeout=120
    )
    original = (module / ".k1-out/screen.ll").read_text()
    ir = re.sub(r"(?m)^(attributes #\d+ = \{ [^\n]*?)nocreateundeforpoison ", r"\1", original)
    ir, count = re.subn(r"(?m)^(define [^\n]*\)) (#[0-9]+.*\{)$", r"\1 sanitize_address \2", ir)
    if not count or count != len(re.findall(r"(?m)^define ", original)):
        raise RuntimeError("unrecognized IR shape")
    (module / "checked.ll").write_text(ir)
    flags = ["clang", "-mmacosx-version-min=15.0", "-fsanitize=address"]
    subprocess.run([*flags, "-O1", "-c", "checked.ll", "-o", "checked.o"], cwd=module, check=True)
    subprocess.run(
        [
            *flags,
            "checked.o",
            module.parent / "text/libs/libredunicode.a",
            K1_HOME / "modules/core/libs/libk1rt.a",
            "-o",
            target,
        ],
        cwd=module,
        check=True,
    )
    symbols = subprocess.check_output(["nm", "-u", target], text=True)
    hooks = sorted(set(re.findall(r"__asan_report_(?:load|store)\w+", symbols)))
    if not all(any(kind in h for h in hooks) for kind in ("load", "store")):
        raise RuntimeError("missing ASan checks")
    return {"functions": count, "hooks": hooks}


def build(mode):
    target = executable(mode)
    target.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        module = Path(tmp) / "screen"
        module.mkdir()
        for name in ("keyboard", "storage", "history", "text"):
            sibling = module.parent / name
            sibling.mkdir()
            for file in (ROOT / "candidate" / name).glob("*.k1"):
                shutil.copy2(file, sibling)
        bridge_mode = "release" if mode == "release" else "debug"
        archive = ROOT / ".work/phase2" / bridge_mode / "libs/libredunicode.a"
        library = module.parent / "text/libs/libredunicode.a"
        library.parent.mkdir()
        shutil.copy2(archive, library)
        lib_hash = sha(library.read_bytes())
        for path in SOURCE.glob("*.k1"):
            shutil.copy2(path, module)
        if mode == "asan":
            built = module / "checked"
            info = instrument(module, built)
        else:
            log = target.parent / "k1.log"
            with log.open("w") as stream:
                for action in ("test", "build"):
                    result = subprocess.run(
                        ["k1", action, ".", *FLAGS[mode], "--no-cache"],
                        cwd=module,
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                        timeout=120,
                    )
                    if result.returncode:
                        raise RuntimeError(log.read_text()[-1500:])
            output = log.read_text()
            totals = re.findall(
                r"screen (static )?test results: (\d+) passed, (\d+) failed(?:, (\d+) skipped)?",
                output,
            )
            if (
                len(totals) != 2
                or any(int(n) == 0 or int(e) or int(s or 0) for _, n, e, s in totals)
                or "Sanitizer" in output
                or "runtime error:" in output
            ):
                raise RuntimeError(output[-1500:])
            info = {"static" if tag else "native": int(n) for tag, n, _, _ in totals}
            built = module / ".k1-out/screen"
        # Preserve the signed file's inode. An older process may still have
        # the previous executable mapped when a clean rebuild finishes.
        built.replace(target)
    info["unicode"] = lib_hash
    print(mode, info, flush=True)
    return {**info, "sha256": sha(target.read_bytes())}


def malformed():
    good = WORD.pack(1) + start(50, 12, 0, "ok")
    done = WORD.pack(0)
    key = WORD.pack(ord("l"))
    initial = good + done

    def case(w=50, h=12, flags=0, text=""):
        return WORD.pack(1) + start(w, h, flags, text) + done

    return {
        "empty": (b"", 0),
        "zero-count": (done, 0),
        "too-many": (WORD.pack(129), 0),
        "narrow": (case(w=47), 0),
        "tall": (case(h=101), 0),
        "wide": (case(w=241), 0),
        "short": (case(h=9), 0),
        "model": (case(flags=4), 0),
        "oversized": (case(text="a" * 65537), 0),
        "utf8": (good[:-2] + b"\xc0\x80" + done, 0),
        "short-header": (good[:16], 0),
        "short-text": (good[:-1], 0),
        "partial-key": (good + key[:3], 1),
        "surrogate": (good + WORD.pack(0xD800) + done, 1),
        "unknown-event": (good + WORD.pack(0x110003) + done, 1),
        "control": (good + WORD.pack(0x85) + done, 1),
        "resize": (good + WORD.pack(resize(47, 24)) + done, 1),
        "trailing": (initial + b"x", 1),
        "late": (good + key + WORD.pack(0x7F) + done, 2),
    }


def invalid(binary):
    valid = replay(binary, [("ok", 50, 12, 0, "ok", "l")])[0][1]
    for name, (data, n) in malformed().items():
        try:
            stream = BytesIO(invoke(binary, data, valid=False))
            for frame in valid[:n]:
                if normalized(read_frame(stream)) != normalized(frame):
                    raise ValueError("prior frame changed")
            if stream.read(1):
                raise ValueError("partial or extra output")
        except Exception as exc:
            raise ValueError(f"{name} rejection: {exc}") from exc
    return list(malformed())


def check_group(group, cases, receipt, info):
    try:
        expected = None
        counts = {}
        programs = {f"rust-{m}": oracle(m) for m in PROFILES}
        programs.update({m: executable(m) for m in info["builds"]})
        for name, binary in programs.items():
            rows = replay(binary, cases)
            if expected is None:
                expected = rows
            compare(expected, rows)
            if group == "visible":
                witnesses(rows)
                if challenge(rows) != receipt["challenges"]:
                    raise ValueError("fault coverage changed")
            records = commitments(cases, rows)
            if group == "review":
                digest = sha(json.dumps(records, sort_keys=True).encode())
                if digest != info.setdefault("review_sha256", digest):
                    raise ValueError("review frame drift")
            elif records != receipt[group]:
                raise ValueError(f"unexpected {group} frame digest")
            counts[name] = {
                "cases": len(cases),
                "frames": sum(r["frames"] for r in records),
                "cells": sum(r["cells"] for r in records),
                "failed": 0,
                "skipped": 0,
            }
        info[group] = counts
        print(group, len(programs), "builds", counts["release"], flush=True)
    except Exception:
        if group == "reserved":
            raise RuntimeError("reserved frame mismatch") from None
        raise


def check(score):
    os.environ.pop("NO_COLOR", None)
    os.environ["UBSAN_OPTIONS"] = "halt_on_error=1"
    # Select the exact compiler we hash, including for the LLVM pass.
    os.environ["K1_HOME"] = str(K1_HOME)
    os.environ["PATH"] = str(K1_HOME / "bin") + os.pathsep + os.environ["PATH"]
    receipt = fixed()
    start = snapshot()
    scored = WORK / "verified.json"
    if score and scored.exists() and json.loads(scored.read_bytes())["sources"] != start:
        raise RuntimeError("a changed candidate needs a fresh reserved cohort")
    baseline = json.loads((ROOT / "reports/phase-0.json").read_bytes())["tools"]
    tools = {
        "k1_sha256": sha((K1_HOME / "bin/k1").read_bytes()),
        "rust": subprocess.check_output(["rustc", "-Vv"], text=True).strip(),
        "sdk": subprocess.check_output(["xcrun", "--show-sdk-version"], text=True).strip(),
        "python": sys.version.split()[0],
    }
    if any(baseline[k] != v for k, v in tools.items()):
        raise RuntimeError("toolchain changed")
    info = {
        "sources": start,
        "tools": tools,
        "reference": receipt["source"],
        "oracles": {m: sha(oracle(m).read_bytes()) for m in PROFILES},
        "builds": {m: build(m) for m in [*FLAGS, "asan"]},
    }
    check_group("visible", list(public()), receipt, info)
    check_group("review", list(review()), receipt, info)
    info["malformed"] = {m: invalid(executable(m)) for m in info["builds"]}
    for m in PROFILES:
        info["malformed"]["rust-" + m] = invalid(oracle(m))
    print("Rejected", len(malformed()), "malformed streams per build", flush=True)
    if score:
        check_group("reserved", hidden(receipt), receipt, info)
    if snapshot() != start or fixed() != receipt:
        raise ValueError("source drift")
    if {m: sha(oracle(m).read_bytes()) for m in PROFILES} != info["oracles"]:
        raise ValueError("reference binary drift")
    for m, d in info["builds"].items():
        if sha(executable(m).read_bytes()) != d["sha256"]:
            raise ValueError("binary drift")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--score", action="store_true", help="use the reserved cohort on a reviewed snapshot"
    )
    check(parser.parse_args().score)
