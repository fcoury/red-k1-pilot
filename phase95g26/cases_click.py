"""SGR clicks in real, isolated project search panels."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g25"))
from cases_activate import case, DOT, TARGET, SOURCE, TITLE, EXPORT, F4, TOGGLE


def click(row, column=4, button=0, release=True):
    # One-based panel row and column. Row zero is the title.
    return dict(row=row, column=column, button=button, release=release)


def pair(row, column=4, second=None, button=0):
    return [click(row, column, button), click(row, column if second is None else second, button)]


def public():
    yield case("select", click(3))
    yield case("second", pair(2))
    yield case("other-column", pair(3, 1, 64))
    yield case("different", [click(3), click(4)])
    yield case("third", [click(4), *pair(2)])
    yield case("keyboard", click(4), "Enter")
    yield case("last", pair(6, 64))
    yield case("title", [click(4), click(0), click(4)])
    yield case("blank", [click(2), click(8), click(2)])
    yield case("inactive", "Escape", click(2), "j")
    yield case("from-editor", "Escape", pair(5))
    yield case("repeat", pair(2), pair(4))
    yield case("resize", "resize-95-20", pair(4))
    yield case("narrow", pair(3, 1, 48), width=48, height=12)
    yield case("short", pair(7), width=104, height=10, count=12)
    yield case("scrolled", "G", pair(3), count=30)
    yield case("light", pair(3), light=True)
    yield case("dirty", pair(2), dirty=True)
    yield case("unicode", pair(2), body="é foo.bar\n月 foo.bar\n")
    yield case("hidden-preview", pair(4), before=[F4, "Down"])
    yield case("replaced", pair(1), body="foo.bar\n  foo.barx\n", after=["x", EXPORT])
    yield case("inactive-id", pair(2), after=["x"])
    yield case("below", pair(4), both=True, dismiss="C-s")
    yield case("right", pair(3), both=True, width=144, dismiss="C-v")


def variants(seed):
    rng = random.Random(seed)
    for n in range(16):
        text = f"sun{rng.getrandbits(24):06x}"
        count = rng.randrange(5, 11)
        row = rng.randrange(2, count + 1)
        column = rng.randrange(1, 65)
        body = "".join(
            f"t{i:02} " + rng.choice(["", "  ", "é ", "月 "]) + text + "\n" for i in range(count)
        )
        steps = rng.choice(
            [
                [click(row, column)],
                [pair(row, column, 1)],
                ["Escape", pair(row, column)],
                [[click(1), *pair(row, column)]],
                [click(row, column), "Enter"],
            ]
        )
        yield case(
            f"reserved-{n}",
            *steps,
            width=rng.choice([96, 120, 132]),
            height=rng.choice([18, 24, 28]),
            light=n % 2 == 0,
            body=body,
            query=text,
            count=count,
        )
