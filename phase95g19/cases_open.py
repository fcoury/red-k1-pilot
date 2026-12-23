"""A unique result file keeps selection order independent of traversal order."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g18"))
from cases_find import case, SOURCE

TARGET = "lib/blue.txt"
WORD = "orchid39"


def journey(
    name,
    *,
    path=TARGET,
    body="start\n   orchid39 opens\nend\n",
    query=WORD,
    down=0,
    preload=False,
    dirty=False,
    light=False,
    replace="",
    cancel=False,
):
    files = {path: body}
    return case(name, query, files=files, light=light) | dict(
        path=path, down=down, preload=preload, dirty=dirty, prior=replace, cancel=cancel
    )


def public():
    yield journey("new")
    yield journey("reuse", preload=True)
    yield journey("current", path=SOURCE)
    yield journey("one", body="orchid39\n")
    yield journey("two", body="orchid39 A\n   orchid39 B\n", down=1)
    yield journey("three", body="orchid39 A\n   orchid39 B\nx orchid39 C\n", down=2)
    yield journey("many", body="orchid39 and orchid39\n")
    yield journey("nested", path="a/b/c/blue.txt")
    yield journey("root", path="plain.txt")
    yield journey("dash", path="lib/deep-blue.txt")
    yield journey("emoji", body="🌙 orchid39\n")
    yield journey("combining", body="a\u0301🌙 orchid39\n")
    yield journey("wide", body="画画 orchid39\n")
    yield journey("case", body="x Orchid39\n")
    yield journey("regex", query="orchid[0-9]+")
    yield journey("no-lf", body="no lf\n   orchid39")
    yield journey("crlf", body="hi\r\nhello orchid39\r\n")
    yield journey("replaced", replace="amber")
    yield journey("after-miss", replace="notfound872")
    yield journey("abort", cancel=True)
    yield journey("dirty-source", dirty=True)
    yield journey("light", light=True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        stem = "bud" + format(rng.getrandbits(32), "08x")
        prefix = rng.choice(["   ", "🌙 ", "a\u0301 ", "one ", "画 "])
        down = i % 2
        body = (
            "plain\n" * rng.randrange(5)
            + ("first " + stem + "\n") * down
            + prefix
            + stem
            + " shade\n"
        )
        yield journey(
            f"reserved-{i}",
            body=body,
            query=stem,
            path="assets/f" + str(rng.randrange(1000)) + ".txt",
            down=down,
            light=bool(i % 3),
            preload=bool(i % 4 == 0),
        )
