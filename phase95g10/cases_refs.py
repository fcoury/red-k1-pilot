"""Reference locations use zero-based UTF-16 positions."""

import random
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g9"))
from cases_w import FILES, PLUGIN, span


def location(line, col=3, file="sample.rs", last=None):
    region = span(line, col)
    if last is not None:
        region["end"] = dict(line=last, character=0)
    return dict(uri="$" + file, range=region)


def case(
    name, result, move="", query="", down=0, accept=True, settings="", files=FILES, wait=False
):
    return dict(
        name=name,
        result=result,
        move=move,
        query=query,
        down=down,
        accept=accept,
        settings=settings,
        files=files,
        wait=wait,
    )


def base():
    return [location(5), location(1, 3, "other.rs"), location(6)]


def public():
    yield case("first", base())
    yield case("next", base(), down=1)
    yield case("filter", base(), query="other")
    yield case("cancel", base(), down=2, accept=False)
    yield case("same-line", [location(0, 7), *base()])
    yield case("same-row-other-file", [location(0, 7), location(0, 7, "other.rs")])
    yield case("empty", [])
    yield case("null", None)
    yield case("only-current", [location(0, 7)])
    yield case("automatic", [location(6)])
    yield case("inclusive-end", [location(1, 4, last=5), location(1, 3, "other.rs")], move="5j3l")
    yield case("above-below", base(), move="6j3l")
    yield case("wide", [location(3, 6, "other.rs")], move="8j5l")
    yield case("combining", base(), move="9j5l")
    yield case("no-icons", base(), settings="[plugin_config.lsp_symbols.icons]\nenabled=false")
    yield case(
        "icon", base(), settings='[plugin_config.lsp_symbols.icons.overrides]\nreference="R"'
    )
    yield case("wait", base(), wait=True)
    yield case("batch", [location(0)] + base() * 22, down=1)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        choices = [*base(), location(0, 7), location(2, 3, "other.rs"), location(7)]
        result = rng.sample(choices, rng.randrange(1, len(choices) + 1))
        move = rng.choice(["", "5j", "6j3l", "7j", "8j5l"])
        yield case(
            f"locations-{i}",
            result,
            move=move,
            accept=rng.choice([True, False]),
            down=rng.randrange(2) if len(result) > 2 else 0,
        )
