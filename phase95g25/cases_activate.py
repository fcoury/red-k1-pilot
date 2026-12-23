"""Public and seeded journeys through the exported results panel."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g24"))
from cases_panel import example, DOT, TITLE, EXPORT, TARGET, SOURCE, F4, TOGGLE


def case(name, *steps, dismiss="Escape", width=120, height=24, **opts):
    return example(
        name,
        *(steps or ["Enter"]),
        width=width,
        height=height,
        dismiss=dismiss,
        navigate=True,
        **opts,
    )


def public():
    yield case("first")
    yield case("second", "j", "Enter")
    yield case("reuse", "Down", "Enter", "Down", "Enter", "Up", "Enter")
    yield case("twice", "Enter", "Enter")
    yield case("last", "G", "Enter", count=12)
    yield case("first-again", "G", "g", "Enter", count=11)
    yield case("different-mark", before=["Down", "Down"])
    yield case("dismiss-cc", "j", "Enter", dismiss="C-c")
    yield case("dirty-source", "j", "Enter", dirty=True)
    yield case("light", "G", "k", "Enter", light=True)
    yield case("narrow", "Down", "Enter", width=64)
    yield case("short", "j", "Enter", width=110, height=12)
    yield case("resize", "resize-94-19", "j", "Enter")
    yield case("unicode", "j", "Enter", body="header\né foo.bar\n月 foo.bar\n")
    yield case("combining", body="e\u0301 foo.bar\n")
    yield case("hidden", "j", "Enter", before=[F4])
    yield case(
        "toggle", "G", "Enter", grant=True, before=[TOGGLE], body="foo.bar\nfooXbar\n  foo.bar\n"
    )
    yield case("replaced", body="foo.bar\n    foo.barx\n", after=["x", EXPORT])
    yield case("changed-query", after=["x"])
    yield case("restore-query", "j", "Enter", after=["x", "BSpace"])
    yield case("miss", body="untouched\n")
    yield case("empty", query="")
    yield case("split-below", "j", "Enter", both=True, dismiss="C-s")
    yield case("split-right", "j", "Enter", both=True, dismiss="C-v", width=144)


def variants(seed):
    rng = random.Random(seed)
    for n in range(16):
        term = f"lamp{rng.getrandbits(24):06x}"
        count = rng.randrange(4, 10)
        body = "".join(
            f"t{i:02} " + rng.choice(["", "é ", "ab ", "月 "]) + term + "\n" for i in range(count)
        )
        steps = rng.choice(
            [
                ["j", "Enter"],
                ["Down", "Enter", "j", "Enter"],
                ["G", "k", "Enter"],
                ["Enter", "j", "Enter", "g", "Enter"],
            ]
        )
        yield case(
            f"reserved-{n}",
            *steps,
            width=rng.choice([90, 118, 136]),
            height=rng.choice([18, 24, 28]),
            light=bool(n % 2),
            body=body,
            query=term,
            count=count,
            before=[F4] if n % 3 == 0 else [],
        )
