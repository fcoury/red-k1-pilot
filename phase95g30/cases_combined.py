"""Ordered combined visibility journeys in single-target projects."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g29"))
from cases_ignored import (
    case as previous,
    DOT,
    HIDE,
    IGNORE,
    RESET,
    TOGGLE,
    OLD,
    NEW,
    DEL,
    SOURCE,
    BODY,
    RULES,
)

COMBINE = "C-e"
TARGET = ".cache/brush.txt"


def case(name, *steps, path=TARGET, **kw):
    return previous(name, *steps, path=path, **kw)


def public():
    yield case("empty", COMBINE, COMBINE)
    yield case("show", DOT, COMBINE)
    yield case("ignored-only", DOT, COMBINE, initial_ignored=True)
    yield case("hidden-only", DOT, COMBINE, initial_hidden=True)
    yield case("both", DOT, COMBINE, initial_hidden=True, initial_ignored=True)
    yield case("before", COMBINE, DOT, COMBINE)
    yield case("literal", TOGGLE, DOT, COMBINE)
    yield case("restored", DOT, COMBINE, initial=False, initial_ignored=True)
    yield case("reset", COMBINE, DOT, RESET)
    yield case("after-reset", RESET, COMBINE, DOT, initial_hidden=True, initial=False)
    yield case("independent", DOT, IGNORE, COMBINE, IGNORE, COMBINE)
    yield case("reverse", HIDE, DOT, COMBINE, COMBINE)
    yield case("clear", COMBINE, "月", DEL, COMBINE, body="月\n")
    yield case("visible", DOT, COMBINE, COMBINE, path="lib/brush.txt", extra={".ignore": RULES})
    yield case("hidden", DOT, COMBINE, path=".brush.txt", extra={".ignore": RULES})
    yield case("ignored", DOT, COMBINE, path="lib/brush.txt")
    yield case("metadata", COMBINE, DOT, path=".git/brush.txt")
    yield case("invalid", "orchid30[", COMBINE, TOGGLE, RESET)
    yield case("draft", "foo.", OLD, COMBINE, NEW, entries=["^Cobalt"])
    yield case("first", DOT, COMBINE, accept="Enter")
    yield case("position", COMBINE, DOT, "Down", accept="Enter")
    yield case("below", DOT, COMBINE, accept="C-s", both=True)
    yield case("right", DOT, COMBINE, "Down", accept="C-v", both=True)
    yield case("light", COMBINE, TOGGLE, DOT, light=True)


def variants(seed):
    rng = random.Random(seed)
    for n in range(16):
        stem = f"q{rng.getrandbits(32):08x}"
        path = rng.choice([".box/test.txt", "src/.out.txt", "build/nested/test.txt", ".marks.txt"])
        body = (
            "intro\n" * rng.randrange(1, 5)
            + rng.choice(["", "  ", "é ", "雪 ", "👩‍💻 "])
            + stem
            + ".t\n"
            + stem
            + "Xt\n"
        )
        query = stem + ".t"
        h, i = bool(n & 1), bool(n & 2)
        steps = rng.choice(
            [[query, COMBINE], [COMBINE, query], [query, COMBINE, TOGGLE], [TOGGLE, COMBINE, query]]
        )
        if h:
            steps.append(COMBINE)
        accept = rng.choice(["Enter", "Escape", "C-s", "C-v"])
        yield case(
            f"reserved-{n}",
            *steps,
            path=path,
            body=body,
            light=n % 2 == 0,
            accept=accept,
            both=accept.startswith("C-"),
            initial_hidden=h,
            initial_ignored=i,
        )
