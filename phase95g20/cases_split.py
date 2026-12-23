"""Project search split keyboard journeys with an unambiguous result file."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g19"))
from cases_open import journey, SOURCE, TARGET, WORD


def split(name, axis="horizontal", *, motion="2l", cancel=False, **options):
    return journey(name, cancel=cancel, **options) | dict(axis=axis, motion=motion)


def public():
    for axis in ("horizontal", "vertical"):

        def example(name, **kw):
            return split(axis + "-" + name, axis, **kw)

        yield example("new")
        yield example("reuse", preload=True)
        yield example("same", path=SOURCE)
        yield example("same-line", path=SOURCE, body="one orchid39\nlast\n", motion="j2l")
        yield example("second", body="orchid39 A\n  orchid39 B\n", down=1)
        yield example("unicode", body="first\n画 🌙 orchid39\n")
        yield example("nested", path="lib/sub/blue.txt")
        yield example("dirty", dirty=True)
        yield example("replace", replace="amber")
        yield example("cancel", cancel=True)
        yield example("light", light=True)
        yield example("moved", motion="2j4l")


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = "bud" + format(rng.getrandbits(32), "08x")
        n = rng.randrange(1, 5)
        down = (i // 2) % 2
        prefix = rng.choice(["    ", "é ", "a\u0301 ", "画 ", "🌙 "])
        body = "first\n" * n + ("one " + token + "\n") * down + prefix + token + " leaf\n"
        path = SOURCE if i % 5 == 0 else "plants/f" + str(rng.randrange(1000)) + ".txt"
        yield split(
            f"reserved-{i}",
            rng.choice(["horizontal", "vertical"]),
            body=body,
            query=token,
            path=path,
            preload=i % 3 == 0 and path != SOURCE,
            down=down,
            light=bool(i % 2),
        )
