"""Build a clean standalone K1 module and verify entire histories against Rust."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK, PROFILES
from cases import public, variations
import freeze
from freeze import oracle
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

sys.path.insert(0, str(ROOT / "migration"))
from phase65 import validate
from phase65.validate import snapshot


def fixed():
    return validate.fixed(5, freeze)


def executable(mode):
    return WORK / mode / "keyboard"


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
    elif group == "architecture":
        actual = validate.review_digest(records)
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
        if group in ("reserved", "fresh"):
            raise RuntimeError("private score mismatch") from None
        raise


def check(score):
    validate.verify(
        5, WORK, freeze, executable, public, review, variations, check_group, invalid, score
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--score", action="store_true", help="use the reserved cohort on a reviewed snapshot"
    )
    check(parser.parse_args().score)
