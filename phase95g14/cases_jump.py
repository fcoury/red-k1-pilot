"""Only visible input journeys. Each column is a one-based terminal cell."""

from pathlib import Path
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase95g13"))
from cases_chain import case, sym, tree, region, DOC, PATH


def cells(text):
    # Fixture alphabet is ASCII, single-cell private icons, CJK and combining accents.
    return sum(
        0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1
        for c in text
    )


def aim(name, label="Box", offset=0, button=0, suffix="M", move="3j12l", **kwargs):
    outline = tree()
    module = outline[0]
    box = module["children"][0]
    method = box["children"][0]
    for node, at in [(module, (0, 4)), (box, (1, 11)), (method, (2, 11))]:
        node["selectionRange"] = region(at, at)
    symbols = kwargs.pop("symbols", outline)
    return case(name, symbols=symbols, **kwargs) | dict(
        label=label, offset=offset, button=button, suffix=suffix, move=move
    )


def public():
    yield aim("parent")
    yield aim("module", "paint ")
    yield aim("method", "draw")
    yield aim("last-cell", offset=2)
    yield aim("icon", offset=-2)
    yield aim("padding", offset=-1)
    yield aim("separator", offset=3)
    yield aim("file", "paint.rs")
    yield aim("blank", "draw", offset=8)
    yield aim("release", suffix="m")
    yield aim("right", button=2)
    yield aim("shift", button=4)
    yield aim("control", button=16)
    yield aim("alt", button=8)
    yield aim("plain", options="nerd_font=false")
    yield aim("light", light=True)
    yield aim("hidden-file", options="show_file=false\nshow_directory=false")
    yield aim("narrow", "draw", path="one/two/three/" * 3 + "paint.rs", width=41)
    yield aim("marker", "…", path="one/two/three/" * 3 + "paint.rs", width=41)
    for title, word, offset in [
        ("wide", "描画", 1),
        ("accent", "écho", 1),
        ("colons", "a::b:c", 2),
    ]:
        node = sym(word, (0, 0), (7, 1))
        node["selectionRange"] = region((2, 11), (2, 15))
        yield aim(title, word, offset, symbols=[node])
    yield aim("utf16", "demo", symbols=[sym("demo", (9, 5), (9, 9))], move="9j5l")
