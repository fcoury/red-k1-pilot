"""Build a clean standalone K1 module and compare complete frames against Rust."""

import argparse
import json
from io import BytesIO
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK, PROFILES
from cases import public, variations
import freeze
from freeze import oracle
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

sys.path.insert(0, str(ROOT / "migration"))
from phase65 import validate
from phase65.validate import snapshot


def fixed():
    return validate.fixed(6, freeze)


def executable(mode):
    return WORK / mode / "screen"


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


def invalid(binary, _is_rust):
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
            elif group == "architecture":
                if validate.review_digest(records) != receipt[group]:
                    raise ValueError("architecture frame drift")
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
        if group in ("reserved", "fresh"):
            raise RuntimeError("reserved frame mismatch") from None
        raise


def check(score):
    validate.verify(
        6, WORK, freeze, executable, public, review, variations, check_group, invalid, score
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--score", action="store_true", help="use the reserved cohort on a reviewed snapshot"
    )
    check(parser.parse_args().score)
