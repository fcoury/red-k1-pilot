"""Repeat the G.20 open/close/undo cycle with one searchable result file."""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "phase95g21"), str(ROOT / "phase95g3")]
from verify_recall import WORK, fixed, host, verify, require
from reference_recall import red, PROFILES, compare
from review_split import check, examples


def run(exe, worker):
    c = next(c for c in examples() if c["name"] == "repeat")
    # The temporary Rust preference file can contain the previous query.
    c["files"][".ignore"] = "red/\n*.lua\n"
    actual = check(exe, worker, c)
    require(actual["frames"][-1]["file"] == "blue.txt", "unexpected destination")
    require(actual["frames"][-1]["position"] == "2:4", "unexpected position")
    require(actual["history"] == ["orchid39", "opens"], "unexpected query order")
    return actual


if __name__ == "__main__":
    fixed()
    info = json.loads((WORK / "verified.json").read_bytes())
    verify(info)
    expected = run(red("debug"), None)
    compare([expected], [run(red("release"), None)])
    for mode in host.MODES:
        compare([expected], [run(host.program(mode), host.worker(mode))])
        print(mode, "matched repeated splits, undo, position and history", flush=True)
    verify(info)
