"""Small Rust documents and LSP responses. All columns use UTF-16 units."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/lsp_symbols.lua"
DOC = """struct Point {
    x: i32,
    y: i32,
}

fn alpha() {}
fn beta() {}
fn gamma() {}
// 😀 delta
// é omega
"""


def span(line, col, length=1):
    return dict(start=dict(line=line, character=col), end=dict(line=line, character=col + length))


def symbol(name, line, col, kind=12, **fields):
    return dict(
        name=name, kind=kind, range=span(line, 0, col + 1), selectionRange=span(line, col), **fields
    )


def functions():
    return [symbol("alpha", 5, 3, detail="fn()"), symbol("beta", 6, 3), symbol("gamma", 7, 3)]


def tree():
    return [
        symbol(
            "Point", 0, 7, 23, children=[symbol("x", 1, 4, 8, detail="i32"), symbol("y", 2, 4, 8)]
        ),
        *functions(),
    ]


def case(name, symbols=None, keys=("Enter",), settings="", doc=DOC):
    return dict(
        name=name,
        symbols=functions() if symbols is None else symbols,
        keys=list(keys),
        settings=settings,
        doc=doc,
    )


def flat(name, line, col, kind=12, **kw):
    return dict(name=name, kind=kind, location=dict(uri="$uri", range=span(line, col)), **kw)


def public():
    yield case("first")
    yield case("next", keys=["Down", "Enter"])
    yield case("cancel", keys=["Down", "Escape"])
    yield case("filter", tree(), ["beta", "Enter"])
    yield case("child", tree(), ["Down", "Enter"])
    yield case(
        "grandchild",
        [
            symbol(
                "Top", 0, 7, 2, children=[symbol("Group", 1, 4, 5, children=[symbol("y", 2, 4, 8)])]
            )
        ],
        ["Down", "Down", "Enter"],
    )
    yield case("flat", [flat("beta", 6, 3, containerName="module")])
    yield case("no-icons", settings="[plugin_config.lsp_symbols.icons]\nenabled = false")
    yield case("override", settings='[plugin_config.lsp_symbols.icons.overrides]\nfunction = "F"')
    yield case("hide", settings='[plugin_config.lsp_symbols.icons.overrides]\nfunction = ""')
    yield case("surrogate", [symbol("delta", 8, 6)])
    yield case("combining", [symbol("omega", 9, 6)])
    yield case("empty", [])
    yield case("fallback", [dict(name="alpha", kind=12, range=span(5, 3))])


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        n = rng.randrange(2, 6)
        lines = [f"fn item{j}() {{}}" for j in range(n)]
        picks = [symbol(f"item{j}", j, 3, rng.choice([12, 6, 23, 8])) for j in range(n)]
        keys = ["Down"] * rng.randrange(n) + [rng.choice(["Enter", "Escape", "Enter"])]
        yield case(f"document-{i}", picks, keys, doc="\n".join(lines) + "\n")
