"""Small document outlines. Every LSP character is a UTF-16 code-unit offset."""

import random
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/barbecue.lua"
DOC = """mod paint {
    struct Box {
        fn draw() {
            work();
        }
        fn size() {}
    }
}
fn free() {}
// 😀abcd
"""
PATH = "src/paint.rs"


def region(a, b):
    return dict(start=dict(line=a[0], character=a[1]), end=dict(line=b[0], character=b[1]))


def sym(name, start=(0, 0), end=(7, 1), kind=12, children=None):
    item = dict(name=name, range=region(start, end), selectionRange=region(start, start), kind=kind)
    if children is not None:
        item["children"] = children
    return item


def tree():
    draw = sym("draw", (2, 8), (4, 9), 6)
    size = sym("size", (5, 8), (5, 20), 6)
    box = sym("Box", (1, 4), (6, 5), 23, [draw, size])
    return [sym("paint", kind=2, children=[box]), sym("free", (8, 0), (8, 12))]


def case(name, steps=(), symbols=None, options="", light=False, path=PATH, body=DOC, width=80):
    settings = 'theme="red-light.json"\n' if light else ""
    if options:
        settings += "[plugin_config.barbecue]\n" + options + "\n"
    return dict(
        name=name,
        steps=list(steps),
        files={path: body},
        symbols=tree() if symbols is None else symbols,
        settings=settings,
        width=width,
    )


def public():
    yield case("nested", ["2j8l", "j", "2j", "3j", "j"])
    yield case("half-open", ["j3l", "l", "5j", "l", "k"])
    yield case("same-line", ["5j7l", "l", "11l", "l"])
    yield case("outside", ["8j", "j", "gg"])
    yield case("emoji", ["9j2l", "l", "l", "2l"], [sym("inside", (9, 3), (9, 7))])
    yield case("light", ["2j9l"], light=True)
    yield case("plain", ["2j9l"], options="nerd_font=false")
    yield case("just-symbols", ["8j", "j"], options="show_file=false\nshow_directory=false")
    yield case("separator", ["2j8l"], options='separator=">"')
    yield case(
        "icons",
        ["2j8l"],
        options='[plugin_config.barbecue.icons.overrides]\nmethod="M"\nmodule="P"',
    )
    yield case("empty", ["j"], [])
    yield case("empty-region", ["l"], [sym("empty", (0, 0), (0, 0))])
    yield case("tie", ["l"], [sym("first"), sym("last")])
    yield case("overlap", ["2l", "l"], [sym("outer"), sym("later", (0, 2), (7, 1))])
    yield case("shorter", ["2l", "l"], [sym("short", (0, 0), (0, 3)), sym("broad")])
    yield case("root", ["2j9l"], path="root.rs")
    yield case("unicode", ["2j9l"], [sym("描画", children=[sym("café", (2, 1), (3, 4))])])
    yield case("narrow", ["2j8l"], path="components/" * 6 + "util.rs", width=51)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        names = rng.sample(
            ["Meter", "origin", "tick", "Display", "select", "drive", "Unit", "Label"], 3
        )
        child = sym(names[2], (0, rng.randint(2, 4)), (0, 8), rng.choice([6, 12, 8]))
        mid = sym(names[1], (0, 1), (1, 4), rng.choice([5, 10, 23]), [child])
        symbols = [sym(names[0], kind=rng.choice([2, 3, 4]), children=[mid])]
        yield case(f"scope-{i}", ["3l", "3l", "2l", "j"], symbols, light=bool(i % 2))
