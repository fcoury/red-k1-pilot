"""Find in Files journeys with one matching file to fix result order."""

from pathlib import Path
import sys
import random

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g27"))
import cases_wheel
from cases_literal import example, DOT, BODY, SOURCE, TARGET, TOGGLE, OLD, NEW, DEL

HIDE = "M-h"
RESET = "F6"
SECRET = ".notes.txt"


def case(name, *steps, path=SECRET, initial_hidden=False, extra=None, **kw):
    c = example(name, *steps, **kw)
    c["files"][path] = c["files"].pop(TARGET)
    if extra:
        c["files"].update(extra)
    return dict(c, path=path, initial_hidden=initial_hidden)


def public():
    yield case("empty", HIDE, RESET)
    yield case("show", DOT, HIDE)
    yield case("back", DOT, HIDE, HIDE)
    yield case("before", HIDE, DOT)
    yield case("reset", DOT, HIDE, RESET)
    yield case("default-reset", RESET)
    yield case("both", DOT, TOGGLE, HIDE, RESET)
    yield case("reverse", HIDE, TOGGLE, DOT, TOGGLE)
    yield case("preserve", DOT, TOGGLE, HIDE, HIDE)
    yield case("restore", DOT, initial_hidden=True, initial=True)
    yield case("restore-literal", DOT, RESET, initial_hidden=True, initial=False)
    yield case("restore-reset", RESET, DOT, HIDE, initial_hidden=True, initial=False)
    yield case("dir", DOT, HIDE, path=".cache/leaf.txt")
    yield case("nested", HIDE, DOT, path="lib/.theme/.ink.txt")
    yield case("visible", DOT, HIDE, RESET, path="lib/plain.txt")
    yield case("ignored", DOT, HIDE, extra={".ignore": "red/\n*.lua\n.notes.txt\n"})
    yield case("git", HIDE, DOT, path=".git/leaf.txt")
    yield case("invalid", "[", HIDE, TOGGLE, RESET)
    yield case("draft", HIDE, "foo.", OLD, NEW, entries=["leaf"])
    yield case("position", HIDE, DOT, "Down", accept="Enter")
    yield case("first", DOT, HIDE, accept="Enter", path=".box/inkling.txt")
    yield case("below", DOT, HIDE, accept="C-s", both=True)
    yield case("right", DOT, HIDE, "Down", accept="C-v", both=True, path="lib/.book.txt")
    yield case("light", DOT, HIDE, TOGGLE, light=True)


def variants(seed):
    rng = random.Random(seed)
    for n in range(16):
        stem = f"m{rng.getrandbits(24):06x}"
        path = rng.choice([".color.txt", "src/.color.txt", ".ink/leaf.txt", "lib/.map/red.txt"])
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
            [[q, HIDE], [TOGGLE, HIDE, q], [q, HIDE, TOGGLE], [HIDE, q, RESET, HIDE]]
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
