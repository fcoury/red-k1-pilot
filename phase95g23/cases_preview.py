"""Visible project rows have short, unique preview text and unambiguous positions."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g22"))
from cases_literal import example, DOT, TARGET, SOURCE, TOGGLE, OLD, NEW, DEL

ALT = "M-p"
F4 = "F4"
NEXT = "PageDown"
PREV = "PageUp"


def sample(
    name,
    *steps,
    count=18,
    query=DOT,
    accept="Escape",
    light=False,
    both=False,
    grant=False,
    navigate=True,
    entries=None,
    body=None,
):
    if body is None:
        body = "".join(f"v{i:02} {query}\n" for i in range(1, count + 1))
    return dict(
        example(name, *steps, body=body, accept=accept, light=light, both=both, entries=entries),
        grant=grant,
        navigate=navigate,
    )


def public():
    yield sample("alt", DOT, ALT)
    yield sample("function", DOT, F4)
    yield sample("restore", DOT, "Down", ALT, F4)
    yield sample("before", ALT, DOT, F4)
    yield sample("before-empty", F4, ALT, DOT)
    yield sample("before-miss", ALT, "nosuch98", F4)
    yield sample("no-matches", "z77", F4, ALT)
    yield sample("error", "[", ALT, F4)
    yield sample("scroll", DOT, NEXT, "Up", ALT, F4)
    yield sample("hidden-page", DOT, ALT, NEXT, F4, accept="Enter")
    yield sample("shown-page", DOT, NEXT, F4, PREV, ALT)
    yield sample("last", DOT, ALT, NEXT, NEXT, F4, ALT)
    yield sample("wide", DOT, "resize-100-24", F4, NEXT, ALT)
    yield sample("resize", DOT, NEXT, F4, "resize-78-20", ALT)
    yield sample("small-list", DOT, "Down", F4, ALT, count=3)
    yield sample("light", DOT, ALT, F4, light=True)
    yield sample("preview-only", DOT, "Down", ALT, F4, navigate=False)
    yield sample("hidden-enter", DOT, "Down", ALT, accept="Enter")
    yield sample("hidden-split", DOT, F4, NEXT, accept="C-s", both=True)
    yield sample("hidden-vsplit", DOT, "Down", ALT, accept="C-v", both=True)
    yield sample("history", "draft", OLD, ALT, NEW, OLD, F4, entries=[DOT])
    yield sample("regex", DOT, F4, TOGGLE, ALT, grant=True, body="v01 foo.bar\nv02 foo_bar\n")
    yield sample("literal-first", TOGGLE, ALT, DOT, F4, grant=True, navigate=False)
    yield sample("edit", DOT, ALT, "x", DEL, F4)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = f"t{rng.getrandbits(20):05x}"
        count = rng.randrange(8, 24)
        first = rng.choice([ALT, F4])
        steps = [token, first] if i % 2 else [first, token]
        steps += rng.choice([["Down"], [NEXT], ["Down", "Down"], [NEXT, "Up"]])
        if i % 3:
            steps += [rng.choice([ALT, F4])]
        key = rng.choice(["Escape", "Enter", "C-s", "C-v"])
        yield sample(
            f"reserved-{i}",
            *steps,
            count=count,
            query=token,
            accept=key,
            light=bool(i % 2),
            both=key.startswith("C-"),
            grant=i % 4 == 0,
        )
