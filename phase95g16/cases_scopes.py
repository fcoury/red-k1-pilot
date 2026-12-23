"""Visible pane pairs with distinct names and identical UTF-16 ranges."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g13"))
from cases_chain import DOC, tree, region, sym

FIRST = "src/paint.rs"
OTHER = "lib/scale.rs"
SECOND = (
    DOC.replace("paint", "scale")
    .replace("Box", "Pen")
    .replace("draw", "move")
    .replace("size", "line")
    .replace("free", "task")
)


def outline(names):
    root, last = tree()
    mid = root["children"][0]
    for item, name in zip([root, mid, *mid["children"], last], names, strict=True):
        item["name"] = name
    return [root, last]


def case(
    name,
    axis="vsplit",
    steps=(),
    same=False,
    options="",
    width=80,
    light=False,
    first=("paint", "Box", "draw", "size", "free"),
    other=("scale", "Pen", "move", "line", "task"),
):
    settings = 'theme="red-light.json"\n' if light else ""
    if options:
        settings += "[plugin_config.barbecue]\n" + options + "\n"
    return dict(
        name=name,
        files={FIRST: DOC, OTHER: SECOND},
        width=width,
        settings=settings,
        symbols={FIRST: outline(first), OTHER: outline(other)},
        same=same,
        axis=axis,
        steps=list(steps),
    )


def public():
    for axis in ("split", "vsplit"):
        yield case(axis, axis, ["2j9l", "focus", "8j"])
        yield case(axis + "-shared", axis, ["2j9l", "focus", "5j9l"], same=True)
        yield case(axis + "-focus", axis, ["focus", "2j8l", "focus", "8j"])
        yield case(axis + "-close", axis, ["2j9l", ":close"])
        yield case(axis + "-survivor", axis, ["2j9l", "focus", ":close"])
        yield case(axis + "-outside", axis, ["9j", "focus", "9j"])
        yield case(axis + "-light", axis, ["5j9l"], light=True)
    yield case("plain", steps=["2j9l"], options="nerd_font=false")
    yield case(
        "no-path", steps=["2j9l", "focus", "8j"], options="show_directory=false\nshow_file=false"
    )
    yield case(
        "icons",
        steps=["2j9l", "focus", "2j9l"],
        options='[plugin_config.barbecue.icons.overrides]\nmethod="M"\nmodule="P"',
    )
    yield case("narrow", steps=["2j9l", "focus", "2j9l"], width=49)
    yield case("resize", steps=["2j9l", "resize:52:19", "resize:93:25"])
    yield case(
        "same-label", steps=["2j9l", "focus", "8j"], other=("paint", "Box", "draw", "size", "free")
    )
    yield case("wide", steps=["2j9l"], other=("画布", "画筆", "描画", "寸法", "処理"))
    yield case("accent", steps=["2j9l"], other=("écran", "Outil", "tracé", "taille", "fin"))
    c = case("utf16", "split", ["9j2l", "l", "focus", "9j2l", "l"])
    for i, path in enumerate(c["symbols"]):
        c["symbols"][path].append(sym("smile" + str(i), (9, 3), (9, 5)))
    yield c
    yield case("root-and-leaf", "split", ["2j7l", "l", "h", "focus", "8j"], same=True)
