"""Build a clean standalone K1 module and verify entire histories against Rust."""

import argparse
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
from harness import (
    WORD,
    sha,
    stable,
    compare,
    challenge,
    pack,
    invoke,
    replay,
    commitments,
    witnesses,
)
from harness import parse_k1, parse_rust
from regressions import review, check_macro

SOURCE = ROOT / "candidate/keyboard"
K1_HOME = Path(os.environ.get("K1_HOME", "/opt/homebrew/share/k1/v2026.12.02"))
FLAGS = {"debug": ["--debug"], "release": ["--optimize"], "sanitize": ["--debug", "--sanitize"]}


def snapshot():
    paths = [
        *SOURCE.glob("*.k1"),
        SOURCE / "README.md",
        *HERE.glob("*.py"),
        *HERE.glob("*.rs"),
        HERE / "baseline.json",
        HERE / "review.json",
        HERE / "contract.md",
    ]
    return {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in sorted(paths)}


def executable(mode):
    return WORK / mode / "keyboard"


def instrument(module, target):
    # As in Phase 2 the stock K1 sanitizer flag only linked the runtime.
    # Mark all emitted functions and audit the final load and store hooks.
    subprocess.run(
        ["k1", "build", ".", "--emit-llvm", "--no-cache"], cwd=module, check=True, timeout=120
    )
    original = (module / ".k1-out/keyboard.ll").read_text()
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
        module = Path(tmp) / "keyboard"
        module.mkdir()
        for name in ("storage", "history", "text"):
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
                r"keyboard (static )?test results: (\d+) passed, (\d+) failed(?:, (\d+) skipped)?",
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
            built = module / ".k1-out/keyboard"
        # Preserve the signed file's inode. An older process may still have
        # the previous executable mapped when a clean rebuild finishes.
        built.replace(target)
    info["unicode"] = lib_hash
    print(mode, info, flush=True)
    return {**info, "sha256": sha(target.read_bytes())}


def malformed():
    case = ("ok", 0, "ab", "iX\x1bu")
    payload = pack([case])
    return {
        "empty": b"",
        "bad-count": WORD.pack(0),
        "too-many": WORD.pack(1025),
        "bad-model": pack([("bad", 2, "", "")]),
        "big-doc": pack([("bad", 0, "x" * 65537, "")]),
        "big-keys": pack([("bad", 0, "", "l" * 4097)]),
        "short-word": payload[:-1],
        "short-body": payload[:13],
        "trailing": payload + b"x",
        "bad-utf8": payload[:12] + b"\xc0\x80" + payload[14:],
        "surrogate": payload[:-4] + WORD.pack(0xD800),
        "out-of-range": payload[:-4] + WORD.pack(0x110000),
        "control": payload[:-4] + WORD.pack(0x85),
        "late-failure": pack([case, case])[:-4] + WORD.pack(0),
    }


def invalid(binary, is_rust):
    failures = malformed()
    for name, data in failures.items():
        try:
            output = invoke(binary, data, valid=False)
            if name == "late-failure" and output:
                prior = [("ok", 0, "ab", "iX\x1bu")]
                if is_rust:
                    previous = parse_rust(output, prior)
                else:
                    if output[:4] != WORD.pack(2):
                        raise ValueError("incorrect count on failure")
                    if len(output) == 4:
                        continue
                    previous = parse_k1(WORD.pack(1) + output[4:], prior)
                compare(replay(binary, prior, is_rust), previous)
            elif output and (is_rust or len(data) < 4 or output != data[:4]):
                raise ValueError("emitted states for an invalid scenario")
        except Exception as exc:
            raise ValueError(f"bad rejection {name}: {exc}") from exc
    return list(failures)


def check_trace(group, cases, rows, receipt):
    records = commitments(cases, rows)
    if group == "review":
        check_macro(rows)
        actual = {
            "cases": len(records),
            "keys": sum(row["keys"] for row in records),
            "states": sum(len(states) for _, states in rows),
            "sha256": sha(stable(records)),
        }
    else:
        actual = records
    if actual != receipt[group]:
        raise ValueError(f"trace digest mismatch in {group}")


def reference(group, cases, receipt):
    rows = None
    for mode in PROFILES:
        current = replay(oracle(mode), cases, True)
        check_trace(group, cases, current, receipt)
        if rows is None:
            rows = current
        compare(rows, current)
    if group == "visible":
        witnesses(rows)
        if challenge(rows) != receipt["challenges"]:
            raise RuntimeError("lost fault coverage")
    return rows


def check_group(group, cases, receipt, info):
    try:
        rows = reference(group, cases, receipt)
        info[group] = {}
        for mode in info["builds"]:
            result = replay(executable(mode), cases)
            compare(rows, result)
            if group == "visible":
                witnesses(result)
            check_trace(group, cases, result, receipt)
            info[group][mode] = {
                "cases": len(cases),
                "keys": sum(len(t) for *_, t in cases),
                "states": sum(len(s) for _, s in result),
                "failed": 0,
                "skipped": 0,
            }
            print(group, mode, info[group][mode], flush=True)
    except Exception:
        if group == "reserved":
            raise RuntimeError("private score mismatch") from None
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
    additional = json.loads((HERE / "review.json").read_bytes())
    check_group("review", list(review()), {"review": additional}, info)
    info["malformed"] = {m: invalid(executable(m), False) for m in info["builds"]}
    for m in PROFILES:
        info["malformed"]["rust-" + m] = invalid(oracle(m), True)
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
