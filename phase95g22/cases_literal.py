"""Single-file cases for the original Find in Files Alt-R action."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g21"))
from cases_recall import case, SOURCE, TARGET, OLD, NEW, DEL

TOGGLE = "M-r"
DOT = "foo.bar"
BODY = "header\n  foo.bar\n Fooxbar\n foo[bar\n Foo.bar\n"


def example(
    name, *steps, initial=None, accept="Escape", entries=None, both=False, body=BODY, light=False
):
    return dict(
        case(
            name,
            *steps,
            entries=entries or [],
            plugin=[],
            accept=accept,
            both=both,
            body=body,
            light=light,
        ),
        initial=initial,
    )


def public():
    yield example("empty", TOGGLE)
    yield example("dot", DOT, TOGGLE)
    yield example("round", DOT, TOGGLE, TOGGLE)
    yield example("before", TOGGLE, DOT)
    yield example("empty-twice", TOGGLE, TOGGLE)
    yield example("restored", DOT, initial=False)
    yield example("restore-regex", DOT, TOGGLE, initial=True)
    yield example("reverse", DOT, TOGGLE, initial=False)
    yield example("invalid", "[", TOGGLE, TOGGLE)
    yield example("invalid-first", TOGGLE, "[")
    yield example("case", "Foo.bar", TOGGLE)
    yield example("uppercase", "FOO.BAR", TOGGLE)
    yield example("many", "a+b", TOGGLE, body="a+b and a+b\naaab\nA+B\n")
    yield example("literal-miss", "^foo", TOGGLE, body="foobar\n")
    yield example("change", TOGGLE, "foo.", "b", DEL)
    yield example("after", DOT, TOGGLE, DEL, TOGGLE)
    yield example("unicode", "画.", TOGGLE, body="🌙 画.\n画X\n")
    yield example("history", OLD, TOGGLE, OLD, NEW, entries=["[", DOT])
    yield example("draft", "abc", OLD, TOGGLE, NEW, entries=[DOT])
    yield example("enter", DOT, TOGGLE, accept="Enter")
    yield example("second", DOT, TOGGLE, "Down", accept="Enter")
    yield example("below", DOT, TOGGLE, accept="C-s", both=True)
    yield example("right", "[", TOGGLE, accept="C-v", both=True)
    yield example("light", DOT, TOGGLE, light=True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        stem = f"leaf{rng.getrandbits(28):07x}"
        mark = rng.choice([".", "+", "[", "?"])
        q = stem + mark
        prefix = rng.choice(["   ", "é ", "e\u0301 ", "月 ", "🌙 "])
        body = "head\n" * rng.randrange(1, 5) + prefix + q + " test\n" + stem + "z\n"
        key = rng.choice(["Enter", "Escape", "C-v", "C-s"])
        steps = [q, TOGGLE] if i % 2 else [TOGGLE, q]
        yield example(
            f"reserved-{i}",
            *steps,
            body=body,
            both=key.startswith("C-"),
            accept=key,
            light=i % 3 == 0,
        )
