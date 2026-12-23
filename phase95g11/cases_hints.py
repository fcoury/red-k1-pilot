"""Inlay hint requests and responses use UTF-16 code units."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/inlay_hints.lua"
DOC = "fn main() {\n    let n = read(5);\n    let k = n + 1;\n    paint(n, k);\n}\n"
PARAMETERS = "[plugin_config.inlay_hints]\nparameter_hints = true\n"
LIGHT = 'theme = "red-light.json"\n'


def hint(text=": u32", line=1, col=9, kind=1, **extra):
    item = dict(position=dict(line=line, character=col), label=text, **extra)
    if kind is not None:
        item["kind"] = kind
    return item


def case(name, result=None, settings="", doc=DOC, wrap=False):
    return dict(name=name, result=result, settings=settings, files={"sample.rs": doc}, wrap=wrap)


def sample():
    return [hint(), hint("value:", 1, 17, 2), hint(": usize", 2), hint(": Count", 0, 3)]


def public():
    yield case("type", sample())
    yield case("parameter", sample(), PARAMETERS)
    yield case("light", sample(), LIGHT)
    yield case("parts", [hint([{"value": ": "}, {"value": "Vec"}, {"value": "<u8>"}])])
    yield case("order", [hint(": last", col=16), hint("first", col=2), hint(": equal", col=2)])
    yield case("missing-kind", [hint("absent", kind=None), hint("ignored", kind=3), hint("i32")])
    yield case("blank", [hint(" : "), hint("  "), hint("visible", 2)])
    yield case("unicode", [hint(": 🌐", 0, 6), hint("é", 0, 4)], doc="// 😀 abcd\n")
    yield case("whitespace", [hint("  :   i64   "), hint("  left:  ", 1, 15, 2)], PARAMETERS)
    yield case("hidden-parameters", [hint("arg:", kind=2)])
    yield case("null")
    yield case("empty", [])
    yield case("dense", [hint(f": T{i}", col=17 - i % 15) for i in range(12)])
    yield case("no-newline", [hint(": Done", 4, 1)], doc=DOC.rstrip())
    yield case(
        "tall",
        [hint("top", 0, 1), hint("end", 21, 1)],
        doc="".join(f"let v{i} = 3;\n" for i in range(45)),
    )
    yield case("tabs", [hint("Flag", 0, 4)], doc="\tfoo\n")
    yield case("disabled", sample(), PARAMETERS.replace("true", "false"))
    yield case(
        "mixed", [hint("a:", 3, 10, 2), hint("b:", 3, 13, 2), hint(": C", 1)], LIGHT + PARAMETERS
    )


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        items = []
        for j in range(rng.randrange(1, 9)):
            line = rng.choice([1, 2, 3])
            col = rng.randrange(1, 15)
            kind = rng.choice([1, 1, 2])
            label = f"val{j}:" if kind == 2 else f": T{j}"
            items.append(hint(label if rng.randrange(2) else [dict(value=label)], line, col, kind))
        yield case(f"styles-{i}", items, rng.choice(["", LIGHT]) + rng.choice(["", PARAMETERS]))
