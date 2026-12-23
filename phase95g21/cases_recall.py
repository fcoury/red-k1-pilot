"""Real keystrokes, independent project history and title history."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g20"))
from cases_split import split, WORD, SOURCE, TARGET

OLD = "C-h"
NEW = "C-l"
DEL = "BSpace"
DEFAULT = ["start", "opens", WORD]


def case(
    name, *steps, entries=None, plugin=None, accept="Escape", both=False, body=None, light=False
):
    c = split(name, light=light, **({"body": body} if body else {}))
    c["files"][".ignore"] = "red/\n*.lua\n"
    return dict(
        c,
        steps=list(steps),
        entries=DEFAULT if entries is None else entries,
        plugin=["cobalt"] if plugin is None else plugin,
        accept=accept,
        both=both,
    )


def public():
    yield case("empty", "draft", OLD, NEW, entries=[], plugin=[])
    yield case("older", OLD)
    yield case("no-import", "abc", OLD, NEW, entries=[])
    yield case("clamp", OLD, OLD, OLD, OLD)
    yield case("newest", "abc", NEW, OLD, NEW, NEW)
    yield case("draft", "amber", OLD, OLD, NEW, NEW)
    yield case("empty-draft", OLD, NEW)
    yield case("edit", OLD, "z", OLD, NEW)
    yield case("delete", OLD, DEL, OLD, NEW)
    yield case("duplicate", OLD, OLD, OLD, entries=[WORD, "opens", WORD])
    yield case("single", OLD, OLD, NEW, entries=[WORD])
    yield case("light", OLD, NEW, light=True)
    yield case("wide", "画", OLD, NEW, entries=["月"], body="画\n月\n")
    yield case("accent", OLD, DEL, OLD, NEW, entries=["e\u0301"], body="cafe\u0301\n")
    yield case("regex", OLD, entries=["orchid[0-9]+"])
    yield case("miss", OLD, entries=["missing79"])
    yield case("invalid", OLD, OLD, entries=[WORD, "["])
    yield case("accept", OLD, accept="Enter")
    yield case("promote", OLD, OLD, accept="Enter")
    yield case("typed", WORD, accept="Enter", entries=[])
    yield case("accept-repeat", OLD, accept="Enter", entries=[WORD], plugin=[WORD])
    yield case("both", OLD, accept="Enter", both=True)
    yield case("below", OLD, OLD, accept="C-s", both=True)
    yield case("right", OLD, OLD, accept="C-v", both=True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        a, b, d = ["q" + format(rng.getrandbits(28), "07x") for _ in range(3)]
        steps = [d, OLD] + rng.choice([[OLD], [NEW], [OLD, NEW], [OLD, OLD], [NEW, OLD]])
        key = rng.choice(["C-s", "C-v", "Enter", "Escape"])
        yield case(
            f"reserved-{i}",
            *steps,
            entries=[a, b],
            plugin=[b, a],
            accept=key,
            both=key.startswith("C-"),
            light=bool(i % 2),
            body=f"head\n画 {a}\n   {b}\né {d}\n",
        )
