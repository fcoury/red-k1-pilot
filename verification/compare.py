"""Strict comparator for two JSONL traces. No editor or Cargo dependency."""

import argparse
import copy
import json
from pathlib import Path


class Difference(ValueError):
    pass


def read(path):
    with path.open() as f:
        return [json.loads(line) for line in f]


def index(rows):
    by_id = {}
    for row in rows:
        name = row["id"]
        if name in by_id:
            raise Difference(f"{name}: duplicate case")
        if row.get("status") != "ran":
            raise Difference(f"{name}: {row.get('status')} {row.get('reason', '')}")
        by_id[name] = row
    if not by_id:
        raise Difference("empty trace")
    return by_id


def canonical(row):
    # Only the harness-owned temp directory can change. Do not rewrite document
    # text, wire errors, ordering, revisions or whitespace inside the transcript.
    root = Path(row["directory"])
    if not root.is_absolute() or Path(row["fixture"]) != root / "fixture.txt":
        raise Difference(f"{row['id']}: invalid fixture path")
    return {k: v for k, v in row.items() if k not in ("directory", "fixture")}


def equal(left, right, path):
    if type(left) is not type(right):
        raise Difference(f"{path}: expected {type(left).__name__}, got {type(right).__name__}")
    if isinstance(left, dict):
        if left.keys() != right.keys():
            raise Difference(f"{path}: changed keys {sorted(left.keys() ^ right.keys())}")
        for key in left:
            equal(left[key], right[key], f"{path}.{key}")
    elif isinstance(left, list):
        if len(left) != len(right):
            raise Difference(f"{path}: expected {len(left)} items, got {len(right)}")
        for i, (a, b) in enumerate(zip(left, right)):
            equal(a, b, f"{path}[{i}]")
    elif left != right:
        raise Difference(f"{path}: {repr(left)[:100]} != {repr(right)[:100]}")


def compare(expected, observed):
    a, b = index(expected), index(observed)
    if a.keys() != b.keys():
        raise Difference(
            f"missing {sorted(a.keys() - b.keys())}, unexpected {sorted(b.keys() - a.keys())}"
        )
    for name in a:
        equal(canonical(a[name]), canonical(b[name]), name)


def challenge(rows):
    tests = {}

    def reject(name, mutation):
        changed = copy.deepcopy(rows)
        mutation(changed)
        try:
            compare(rows, changed)
        except Difference as diff:
            tests[name] = str(diff)
        else:
            raise AssertionError(f"accepted injected fault: {name}")

    def wrong_value(items):
        index(items)["P04-final"]["steps"][1]["state"]["revision"] += 1

    def wrong_error(items):
        outcome = index(items)["P06-overflow"]["steps"][2]["outcome"]
        if "error" not in outcome:
            raise AssertionError("missing overflow error in reference")
        outcome["error"] = "unrelated failure"

    def reversed_effects(items):
        effects = index(items)["P08-undo-redo"]["steps"][1]["state"]["effects"]
        effects[-2:] = reversed(effects[-2:])

    def leaked_fragment(items):
        index(items)["P07-reconnect"]["disk"] = "kept discard fresh end\n"

    reject("wrong_value", wrong_value)
    reject("wrong_error", wrong_error)
    reject("reversed_effects", reversed_effects)
    reject("leaked_fragment", leaked_fragment)
    reject("missing_case", lambda a: a.pop())
    reject("duplicate_case", lambda a: a.append(a[0]))
    reject("skipped_case", lambda a: a[0].update(status="skipped", reason="injected"))
    reject("different_file", lambda a: a[0].update(fixture="/tmp/unrelated.txt"))
    moved = copy.deepcopy(rows)
    moved[0].update(directory="/tmp/alternate-root", fixture="/tmp/alternate-root/fixture.txt")
    compare(rows, moved)
    tests["allowed_temp_root"] = "accepted"
    return tests


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected", type=Path)
    parser.add_argument("observed", type=Path)
    args = parser.parse_args()
    try:
        baseline = read(args.expected)
        compare(baseline, read(args.observed))
    except Difference as error:
        parser.exit(1, f"FAIL {error}\n")
    print(f"PASS {len(baseline)} cases")
