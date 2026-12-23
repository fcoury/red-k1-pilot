"""Panel comparisons use short, distinct lines and a single matching file."""

from pathlib import Path
import sys
import random

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g23"))
from cases_preview import sample, DOT, ALT, F4, TOGGLE, TARGET, SOURCE

EXPORT = "C-q"
TITLE = "Project Search Results"


def example(
    name,
    *steps,
    query=DOT,
    count=6,
    width=80,
    height=24,
    before=(),
    after=(),
    dismiss="Escape",
    dirty=False,
    light=False,
    grant=False,
    navigate=False,
    both=False,
    body=None,
):
    c = sample(
        name,
        count=count,
        query=query or DOT,
        light=light,
        both=both,
        navigate=navigate,
        grant=grant,
        body=body,
    )
    return dict(
        c,
        query=query,
        steps=list(steps),
        before=list(before),
        after=list(after),
        dismiss=dismiss,
        width=width,
        height=height,
        dirty=dirty,
    )


def public():
    yield example("basic")
    yield example("two", "Down", "Down", "Up")
    yield example("move", "j", "j", "k")
    yield example("empty", query="")
    yield example("miss", query="never788", body="no results here\n")
    yield example("error", query="[", body="start\nend\n")
    yield example("one", "Down", "Up", count=1)
    yield example("page", "PageDown", "PageUp", count=42)
    yield example("ends", "G", "g", count=42)
    yield example("controls", "C-f", "C-b", count=38)
    yield example("clamp", "G", "Down", "g", "Up", count=4)
    yield example("resize", "resize-105-18", "j", "resize-80-24", count=25)
    yield example("short", "PageDown", "G", "PageUp", height=12, count=21)
    yield example("wide", "G", "k", width=132, count=30)
    yield example("narrow", "j", "j", width=60, count=7)
    yield example("light", "j", "Down", light=True)
    yield example("dirty", "j", dirty=True)
    yield example("cancel", "j", dismiss="C-c")
    yield example("source", "Escape", "j", "C-w w", "j", width=115)
    yield example("snapshot", "j", after=["x"])
    yield example("replace", after=["x", EXPORT])
    yield example("hidden", "Down", before=[F4, "Down"], navigate=True, both=True)
    yield example(
        "literal", "j", before=[TOGGLE], grant=True, body="v01 foo.bar\nv02 foo_bar\nv03 foo.bar\n"
    )
    yield example("selected", "j", before=["Down", "Down"], after=["Down"])


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = f"w{rng.getrandbits(24):06x}"
        count = rng.randrange(4, 32)
        prefix = rng.choice(["", "  ", "é ", "月 "])
        body = "".join(f"m{n:02} {prefix}{token}\n" for n in range(count))
        steps = rng.choice([["j", "k"], ["Down", "Down"], ["PageDown", "PageUp"], ["G", "k", "g"]])
        yield example(
            f"reserved-{i}",
            *steps,
            query=token,
            count=count,
            width=rng.choice([80, 96, 111]),
            height=rng.choice([15, 19, 24]),
            light=i % 2 == 0,
            body=body,
        )
