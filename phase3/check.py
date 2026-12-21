"""Build a clean standalone K1 module and verify entire histories against Rust."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, ROOT, WORK, PROFILES
from cases import visible, op, reset, edit, LIMIT
from freeze import fixed, hidden, oracle
from harness import REPLY, WORD, sha, commitment, compare, challenge, pack, invoke, parse, replay
from model import model

SOURCE = ROOT / "candidate/storage"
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
    return WORK / mode / "storage"


def instrument(module, target):
    # As in Phase 2 the stock K1 sanitizer flag only linked the runtime.
    # Mark all emitted functions and audit the final load and store hooks.
    subprocess.run(
        ["k1", "build", ".", "--emit-llvm", "--no-cache"], cwd=module, check=True, timeout=120
    )
    original = (module / ".k1-out/storage.ll").read_text()
    ir = re.sub(r"(?m)^(attributes #\d+ = \{ [^\n]*?)nocreateundeforpoison ", r"\1", original)
    ir, count = re.subn(r"(?m)^(define [^\n]*\)) (#[0-9]+.*\{)$", r"\1 sanitize_address \2", ir)
    if not count or count != len(re.findall(r"(?m)^define ", original)):
        raise RuntimeError("unrecognized IR shape")
    (module / "checked.ll").write_text(ir)
    flags = ["clang", "-mmacosx-version-min=15.0", "-fsanitize=address"]
    subprocess.run([*flags, "-O1", "-c", "checked.ll", "-o", "checked.o"], cwd=module, check=True)
    subprocess.run(
        [*flags, "checked.o", K1_HOME / "modules/core/libs/libk1rt.a", "-o", target],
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
        module = Path(tmp) / "storage"
        module.mkdir()
        for path in SOURCE.glob("*.k1"):
            shutil.copy2(path, module)
        if mode == "asan":
            info = instrument(module, target)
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
                r"storage (static )?test results: (\d+) passed, (\d+) failed(?:, (\d+) skipped)?",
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
            shutil.copy2(module / ".k1-out/storage", target)
    print(mode, info, flush=True)
    return {**info, "sha256": sha(target.read_bytes())}


def malformed():
    # For failures after an edit, permit the replies to already-completed commands.
    head = struct.pack("<II", 0, 1)
    before = pack([reset("x"), edit(1, 1, "🦉")])
    prefix = struct.pack("<II", 0, 3) + before[8:]
    cases = {
        "empty": b"",
        "bad-count": struct.pack("<II", 0, 4097),
        "zero-count": struct.pack("<II", 0, 0),
        "bad-mode": pack([reset()], 2),
        "first": pack([op(9)]),
        "short-header": head + b"\x01",
        "bad-text": pack([reset("z")])[:-1] + b"\xff",
        "trailing": pack([reset()]) + b"\xff",
        "bad-origin": pack([reset("z", 3)]),
        "oversize": head + struct.pack("<6I", 0, 0, 0, 0, 0, LIMIT + 1),
    }
    for name, cmd in [
        ("bad-op", op(20)),
        ("slot", op(4, 8)),
        ("read", op(5, 8)),
        ("drop", op(6, 8)),
        ("suffix", op(9, text="x")),
    ]:
        cases[name] = prefix + pack([cmd])[8:]
    cases["truncated"] = prefix + pack([edit(0, 1, "abcd")])[8:-1]
    cases["surrogate"] = prefix + pack([edit(0, 1, "abc")])[8:-3] + b"\xed\xa0\x80"
    return cases


def invalid(binary):
    cases = malformed()
    for name, data in cases.items():
        try:
            response = invoke(binary, data, False)
            # The initial count and any earlier successes can be buffered or
            # written. No malformed record may be reported as successful.
            if response and (len(data) < 8 or response[:4] != data[4:8]):
                raise ValueError("incorrect count before failure")
            if len(response) > 4:
                if data[4:8] != WORD.pack(3):
                    raise ValueError("unexpected reply for bad first command")
                prefix = [reset("x"), edit(1, 1, "🦉")]
                count = 1 if len(response) == 4 + REPLY.size + 1 else 2
                prior = prefix[:count]
                rows, _ = parse(prior, WORD.pack(count) + response[4:])
                compare(model(prior), rows)
        except Exception as error:
            raise RuntimeError(f"invalid request {name}: {error}") from error
    return list(cases)


def verify_suite(group, suite, receipt, modes):
    ids = [name for name, _ in suite]
    if ids != [case["id"] for case in receipt[group]] or len(ids) != len(set(ids)):
        raise ValueError("case identity mismatch")
    for (name, steps), entry in zip(suite, receipt[group], strict=True):
        expected = model(steps)
        if commitment(name, steps, expected) != entry:
            raise ValueError(f"fixture changed: {name}")
        for mode, binary in modes.items():
            try:
                rows, stats = replay(binary, steps)
                compare(expected, rows)
                if not mode.startswith("rust"):
                    for row, (_, index_bytes, text_bytes, scanned) in zip(rows, stats, strict=True):
                        if text_bytes < row[0][5] or (row[0][5] and not index_bytes):
                            raise ValueError("incorrect storage counters")
            except Exception as error:
                if group == "reserved":
                    raise RuntimeError(f"private discrepancy in {mode}/{name}") from None
                raise RuntimeError(f"{mode}/{name}: {error}") from error
    result = {
        "histories": len(ids),
        "steps": sum(len(s) for _, s in suite),
        "failed": 0,
        "skipped": 0,
    }
    print(group, result, "each of", list(modes), flush=True)
    return result


def verify_candidate(score):
    os.environ.pop("NO_COLOR", None)
    os.environ["UBSAN_OPTIONS"] = "halt_on_error=1"
    receipt = fixed()
    start = snapshot()
    baseline = json.loads((ROOT / "reports/phase-0.json").read_text())["tools"]
    tools = {
        "k1_sha256": sha((K1_HOME / "bin/k1").read_bytes()),
        "rust": subprocess.check_output(["rustc", "-Vv"], text=True).strip(),
        "sdk": subprocess.check_output(["xcrun", "--show-sdk-version"], text=True).strip(),
        "python": sys.version.split()[0],
    }
    if any(baseline[k] != v for k, v in tools.items()):
        raise RuntimeError("toolchain changed")
    public = list(visible())
    if challenge(oracle("debug"), public) != receipt["challenges"]:
        raise RuntimeError("lost fault coverage")
    builds = {mode: build(mode) for mode in [*FLAGS, "asan"]}
    modes = {f"rust-{m}": oracle(m) for m in PROFILES}
    modes.update({mode: executable(mode) for mode in builds})
    info = {
        "sources": start,
        "tools": tools,
        "builds": builds,
        "reference": receipt["source"],
        "oracles": {m: sha(oracle(m).read_bytes()) for m in PROFILES},
    }
    info["visible"] = verify_suite("visible", public, receipt, modes)
    info["malformed"] = {mode: invalid(binary) for mode, binary in modes.items()}
    print(len(malformed()), "malformed cases rejected per build", flush=True)
    if score:
        info["reserved"] = verify_suite("reserved", hidden(receipt), receipt, modes)
    if fixed() != receipt or start != snapshot():
        raise RuntimeError("artifact drift")
    for mode, meta in builds.items():
        if sha(executable(mode).read_bytes()) != meta["sha256"]:
            raise RuntimeError("changed executable")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true", help="include reserved cases after review")
    verify_candidate(parser.parse_args().score)
