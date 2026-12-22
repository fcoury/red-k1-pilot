"""Visible and randomized terminal journeys for Red's unchanged Lua guide script."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/indent_guides.lua"
DOC = "alpha\n    first\n        nested\n        next\n\n    last\nend\n"
WIDE = "".join(f"{i:02d}abcdef" for i in range(45)) + "\nnext\n"


def case(name, *steps, text=DOC, other="second\n    indented\nend\n", wrap=False, enabled=True):
    return dict(
        name=name,
        steps=list(steps),
        files={"a.txt": text, "b.txt": other},
        wrap=wrap,
        enabled=enabled,
    )


def public():
    yield case("nested", "j", "j", "j", "2j", "k")
    yield case("disabled", "2j", "j", enabled=False)
    yield case("flat", "jj", "j", text="one\ntwo\nthree\n")
    yield case("levels", "3j", "2k", "j", text="x\n    y\n        z\n            w\n    q\n")
    yield case("tabs", "j", "j", "k", text="one\n\ttwo\n\t\tthree\n\tfour\n")
    yield case("mixed", "2j", "k", text="one\n  \ttwo\n    \tthree\n")
    yield case("blanks", "j", "j", "j", "k", text="one\n    two\n\n\n        three\n    four\n")
    yield case("leading", "j", "j", text="\n\n        two\nend\n")
    yield case("trailing", "j", "j", text="top\n    mid\n\n\n")
    yield case("same-row", "j", "l", "ll", "h")
    yield case("switch", "2j", ":bn", "j", ":bp")
    yield case("edit", "j", "i    <Esc>", "u")
    yield case("unicode", "j", "j", text="snow\n    雪山\n        ação\nend\n")
    yield case("scroll", "25j", "10j", "12k", text=DOC * 12)
    yield case("wrap", "j", "j", "k", text="top\n    " + "x" * 120 + "\n        end\n", wrap=True)
    yield case("wrapped-count", "50j", "130l", text=WIDE * 50, wrap=True, enabled=False)
    yield case("wrapped-step", "j" * 50, "130l", text=WIDE * 50, wrap=True, enabled=False)
    yield case("short-file", "j", text="    one\n")


def variants(seed):
    rng = random.Random(seed)
    for i in range(24):
        lines = ["root"]
        for j in range(rng.randrange(5, 13)):
            indent = " " * rng.choice([0, 2, 4, 6, 8, 12, 16])
            lines.append(indent + "item" + str(j))
        lines.append("done")
        yield case(
            f"guide-{i}",
            str(rng.randrange(1, 5)) + "j",
            "k",
            "j",
            text="\n".join(lines) + "\n",
            wrap=rng.choice([True, False]),
        )
