"""Ignored results under the original Find in Files actions."""

from pathlib import Path
import sys
import random

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g28"))
from cases_visibility import case as base, HIDE, RESET, DOT, TOGGLE, OLD, NEW, DEL, SOURCE, BODY

IGNORE = "M-i"
TARGET = "cache/brush.txt"
RULES = "red/\n*.lua\n"


def case(name, *steps, path=TARGET, initial_ignored=False, extra=None, **kw):
    files = {".ignore": RULES + path + "\n"}
    if extra:
        files.update(extra)
    return dict(base(name, *steps, path=path, extra=files, **kw), initial_ignored=initial_ignored)


def public():
    yield case("empty", IGNORE, RESET)
    yield case("show", DOT, IGNORE)
    yield case("reverse", DOT, IGNORE, IGNORE)
    yield case("before", IGNORE, DOT)
    yield case("reset", DOT, IGNORE, RESET)
    yield case("default-reset", RESET)
    yield case("literal", DOT, TOGGLE, IGNORE, RESET)
    yield case("both", IGNORE, HIDE, TOGGLE, DOT, RESET, path=".tmp/paint.txt")
    yield case("hidden", DOT, HIDE, IGNORE, HIDE, path="lib/.old.txt")
    yield case("restore", DOT, initial_ignored=True)
    yield case(
        "restore-both",
        DOT,
        RESET,
        initial_ignored=True,
        initial_hidden=True,
        initial=False,
        path=".foo/brush.txt",
    )
    yield case("restore-literal", DOT, IGNORE, initial_ignored=True, initial=False)
    yield case("dir", DOT, IGNORE, extra={".ignore": RULES + "cache/\n"})
    yield case("nested", DOT, IGNORE, extra={".ignore": RULES, "cache/.ignore": "brush.txt\n"})
    yield case(
        "precedence",
        DOT,
        IGNORE,
        extra={".rgignore": "brush.txt\n", "cache/.ignore": "!brush.txt\n"},
    )
    yield case("visible", DOT, IGNORE, RESET, extra={".ignore": RULES})
    yield case("git", HIDE, IGNORE, DOT, path=".git/brush.txt")
    yield case("invalid", "orchid29[", IGNORE, TOGGLE, RESET)
    yield case("draft", IGNORE, "foo.", OLD, NEW, entries=["^Cobalt"])
    yield case("position", IGNORE, DOT, "Down", accept="Enter")
    yield case("first", DOT, IGNORE, accept="Enter", path="gen/cache/file.txt")
    yield case("below", DOT, IGNORE, accept="C-s", both=True)
    yield case("right", DOT, IGNORE, "Down", accept="C-v", both=True)
    yield case("light", DOT, IGNORE, TOGGLE, light=True)


def variants(seed):
    rng = random.Random(seed)
    for n in range(16):
        stem = f"m{rng.getrandbits(24):06x}"
        path = rng.choice(["color.txt", "src/color.txt", "ink/leaf.txt", "lib/map/red.txt"])
        body = (
            "header\n" * rng.randrange(1, 5)
            + rng.choice(["", "  ", "é ", "月 "])
            + stem
            + ".t\n"
            + stem
            + "Xt\n"
        )
        q = stem + ".t"
        steps = rng.choice(
            [[q, IGNORE], [TOGGLE, IGNORE, q], [q, IGNORE, TOGGLE], [IGNORE, q, RESET, IGNORE]]
        )
        accept = rng.choice(["Enter", "Escape", "C-s", "C-v"])
        yield case(
            f"reserved-{n}",
            *steps,
            path=path,
            body=body,
            light=n % 2 == 0,
            accept=accept,
            both=accept.startswith("C-"),
        )
