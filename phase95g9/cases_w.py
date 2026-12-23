"""Visible workspace searches and fresh generated two-file journeys."""

from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g7"))
from cases_y import PLUGIN, DOC, span

FILES = {
    "sample.rs": DOC,
    "other.rs": "struct Widget;\nfn print_it() {}\nfn update() {}\n// 😀 paint\nfn parse() {}\n",
}


def symbol(name, line, column=3, file="sample.rs", kind=12, container=None):
    item = dict(name=name, kind=kind, location=dict(uri="$" + file, range=span(line, column)))
    if container is not None:
        item["containerName"] = container
    return item


def base():
    return [
        symbol("alpha", 5),
        symbol("x", 1, 4, kind=13),
        symbol("print_it", 1, file="other.rs", container="tools"),
        symbol("Point", 0, 7, kind=23),
    ]


def case(name, initial=None, query="", result=None, down=0, accept=True, settings=""):
    return dict(
        name=name,
        initial=base() if initial is None else initial,
        query=query,
        result=result,
        down=down,
        accept=accept,
        settings=settings,
        files=FILES,
    )


def public():
    yield case("initial")
    yield case("other", down=1)
    yield case("cancel", down=2, accept=False)
    yield case("replace", query="par", result=[symbol("parse", 4, file="other.rs")])
    yield case(
        "filter", query="pri", result=[symbol("print_it", 1, file="other.rs"), symbol("alpha", 5)]
    )
    yield case("new-file", query="bet", result=[symbol("beta", 6)])
    yield case("empty", [], accept=False)
    yield case("nothing", query="none", result=[], accept=False)
    yield case("wide", [symbol("paint", 3, 6, "other.rs")])
    yield case("combining", [symbol("omega", 9, 6)])
    yield case("same-label", [symbol("run", 5), symbol("run", 1, file="other.rs")], down=1)
    yield case("icon", settings='[plugin_config.lsp_symbols.icons.overrides]\nfunction="F"')
    yield case("hide-icons", settings="[plugin_config.lsp_symbols.icons]\nenabled=false")
    yield case(
        "filtered-kind",
        [symbol("value", 1, 4, kind=13), symbol("key", 2, 4, kind=20), symbol("gamma", 7)],
    )
    yield case("escaped-query", query="foo", result=[symbol("foo", 5)], accept=False)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = "task" + str(i)
        rows = []
        for j in range(rng.randrange(1, 5)):
            line, file = rng.choice(
                [(5, "sample.rs"), (6, "sample.rs"), (1, "other.rs"), (2, "other.rs")]
            )
            rows.append(symbol(token + str(j), line, file=file, kind=rng.choice([12, 6, 23, 5, 8])))
        yield case(
            f"query-{i}",
            query=token,
            result=rows,
            down=rng.randrange(len(rows)),
            accept=rng.choice([True, True, False]),
        )
