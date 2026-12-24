"""Repeat the original split, undo and history sequence without searching the temporary XDG home."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "phase95g20"), str(ROOT / "phase95g3")]
import review_split as old


def cases():
    entries = list(old.examples())
    assert len(entries) == 19 and sum(c["name"] == "repeat" for c in entries) == 1
    # G.20 has no ignored-file permission. Its query must have one
    # possible target even after a history write into red/preferences.json.
    for c in entries:
        if c["name"] == "repeat":
            c["files"][".ignore"] = c["files"].get(".ignore", "") + "\nred/\n"
    return entries


if __name__ == "__main__":
    old.fixed()
    info = json.loads((old.WORK / "public.json").read_bytes())
    old.verify(info)
    expected = None
    data = {}
    review = {}
    for mode in [*("rust-" + p for p in old.PROFILES), *old.host.MODES]:
        exe, vm = (
            (old.red(mode[5:]), None)
            if mode.startswith("rust-")
            else (old.host.program(mode), old.host.worker(mode))
        )
        with ThreadPoolExecutor(max_workers=3) as pool:
            outcomes = list(pool.map(lambda c: old.check(exe, vm, c), cases()))
        if expected is None:
            expected = outcomes
        old.compare(expected, outcomes)
        review[mode] = [item["name"] for item in outcomes]
        result = next(item for item in outcomes if item["name"] == "repeat")
        data[mode] = dict(frames=len(result["frames"]), history=result["history"])
        print(mode, len(outcomes), "split checks passed", data[mode], flush=True)
    old.verify(info)
    (ROOT / ".work/phase95g29/prior-g20-review.json").write_text(
        json.dumps(review, indent=2) + "\n"
    )
    (ROOT / ".work/phase95g29/isolated-split.json").write_text(json.dumps(data, indent=2) + "\n")
