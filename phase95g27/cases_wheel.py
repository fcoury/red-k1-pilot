"""Wheel coordinates are panel columns (one-based) and rows (title at zero)."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g26"))
from cases_click import case as base, click, pair, DOT, TARGET, SOURCE, TITLE, EXPORT, F4, TOGGLE


def wheel(down=True, *, row=3, column=5, modifier=0, repeat=1, suffix="M"):
    return dict(
        wheel=65 if down else 64,
        modifier=modifier,
        row=row,
        column=column,
        repeat=repeat,
        suffix=suffix,
    )


def case(name, *steps, lines=None, margin=None, count=44, **opts):
    return dict(base(name, *(steps or [wheel()]), count=count, **opts), lines=lines, margin=margin)


def public():
    yield case("default")
    yield case("keyboard", wheel(), "Enter")
    yield case("reverse", wheel(), wheel(False))
    yield case("at-top", wheel(False))
    yield case("at-bottom", "G", wheel())
    yield case("backward", "G", wheel(False))
    yield case("bottom-limit", wheel(repeat=12))
    yield case("short", count=5)
    yield case("exact", count=21)
    yield case("empty", body="no rows here\n")
    yield case("inactive", "Escape", wheel(), "j", "C-w w")
    yield case("inactive-click", "Escape", wheel(), pair(4))
    yield case("selected", click(11), wheel(), "Enter")
    yield case("mouse", wheel(), pair(2, 1, 64))
    yield case("title", wheel(row=0, column=1))
    yield case("last-cell", wheel(row=21, column=64))
    yield case("narrow", wheel(column=48), width=48, height=10)
    yield case("resize", wheel(), "resize-91-18", wheel(repeat=2), "Enter")
    yield case("step-one", wheel(), lines=1)
    yield case("zero", wheel(), "Enter", lines=0)
    yield case("margin-zero", wheel(), "Enter", margin=0, lines=5)
    yield case("oversized", wheel(), wheel(False), margin=90, lines=70, height=12)
    yield case("light", wheel(repeat=2), light=True, dirty=True)
    yield case("split", wheel(), "Enter", width=146, both=True, dismiss="C-v")


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = f"leaf{rng.getrandbits(24):06x}"
        count = rng.randrange(30, 68)
        width = rng.choice([96, 120, 137])
        height = rng.randrange(14, 26)
        body = "".join(
            f"t{n:02} " + rng.choice(["", "  ", "é ", "月 "]) + token + "\n" for n in range(count)
        )
        move = wheel(
            row=rng.randrange(0, height - 2),
            column=rng.randrange(1, 65),
            repeat=rng.randrange(1, 5),
        )
        steps = rng.choice(
            [
                [move, "Enter"],
                [move, pair(3)],
                [move, wheel(False)],
                ["G", wheel(False, repeat=2), "Enter"],
            ]
        )
        yield case(
            f"reserved-{i}",
            *steps,
            width=width,
            height=height,
            count=count,
            body=body,
            query=token,
            margin=rng.choice([0, 1, 3, 20]),
            lines=rng.choice([1, 2, 4, 7, 100]),
            light=i % 2 == 0,
        )
