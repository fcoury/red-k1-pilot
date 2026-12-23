"""Public and fresh generated large document symbol inputs."""

import random
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g7"))
from cases_y import PLUGIN, case, symbol, flat


def outline(name, n, at=None, early=False, accept=True, style="", settings=""):
    text = []
    entries = []
    for i in range(n):
        label = f"item{i:04d}"
        prefix = "fn "
        if style == "unicode":
            prefix = "// 😀 "
        col = len(prefix.encode("utf-16-le")) // 2
        text.append(f"{prefix}{label}() {{}}")
        if style == "flat":
            item = flat(label, i, col, containerName="module")
        else:
            item = symbol(label, i, col, detail="fn()")
        if style == "tree" and i % 32:
            entries[-1]["children"].append(item)
        else:
            if style == "tree":
                item.update(kind=23, children=[])
            entries.append(item)
    query = "" if at is None else f"item{at:04d}"
    c = case(name, entries, ["Enter" if accept else "Escape"], settings, "\n".join(text) + "\n")
    c.update(total=n, early=early, query=query)
    return c


def public():
    yield outline("threshold", 64, 63)
    yield outline("first-batch", 65, 64)
    yield outline("second-full", 128, 127)
    yield outline("third", 129, 128, True)
    yield outline("previous", 130, 63)
    yield outline("first-target", 131, 0, True)
    yield outline("cancel", 143, 70, True, False)
    yield outline("unfiltered", 200)
    yield outline("flat", 181, 180, True, style="flat")
    yield outline("hierarchy", 257, 254, True, style="tree")
    yield outline("wide", 131, 100, style="unicode")
    yield outline(
        "without-icons", 321, 319, True, settings="[plugin_config.lsp_symbols.icons]\nenabled=false"
    )
    yield outline("large", 1024, 1023, True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        n = rng.randrange(65, 420)
        yield outline(
            f"batch-{i}",
            n,
            rng.randrange(n),
            rng.choice([True, False]),
            rng.choice([True, True, False]),
            rng.choice(["", "flat", "tree", "unicode"]),
        )
