"""Cross-reviewed cases outside the original score. Never load private fixtures."""

from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import harness
from asan import hooks
from build import WORK
from freeze import fixed
from harness import MAX, compare, manifest, replay, witnesses, words


def reject(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("missing duration was accepted")


def main():
    fixed()
    cases = [
        ("empty-timer", 5, "", []),
        ("next-stop", 3, "", [1, 0, MAX]),
        ("double-tab", 3, "\t\t", [2**31, 0, 2]),
        ("wide-prefix", 3, "\tX", [MAX, 0, 2]),
    ]
    malformed = [("empty-timer", 5, [])]
    with patch.object(harness, "invoke", return_value=(words([1, 0]), 0)):
        reject(lambda: replay(None, cases[:1]))
    reject(lambda: compare([("empty-timer", 5, [1])], malformed))
    reject(lambda: manifest(cases[:1], malformed))
    reject(lambda: witnesses(cases[:1], malformed))
    expected = None
    for name in (
        "debug/oracle",
        "release/oracle",
        "debug/text",
        "release/text",
        "sanitize/text",
        "asan/text",
    ):
        rows, _ = replay(WORK / name, cases)
        if expected is None:
            expected = rows
        compare(expected, rows)
        if len(rows[0][2]) != 1:
            raise AssertionError("missing timer")
        for index, low, high in [(1, 9, 12), (2, 7, 11), (3, 7, 11)]:
            data = rows[index][2]
            if data[low] + (data[high] << 32) != 2**32:
                raise AssertionError((name, index))
        print(name, "empty timing and three 64-bit column regressions passed")
    if not all(any(op in hook for hook in hooks(WORK / "asan/text")) for op in ("load", "store")):
        raise AssertionError("missing memory access instrumentation")


if __name__ == "__main__":
    main()
