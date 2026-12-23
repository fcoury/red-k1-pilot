"""Split actions in one-based terminal cells. A label offset is measured in cells."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "phase95g16"), str(ROOT / "phase95g14")]
from cases_scopes import case, FIRST, OTHER, region, sym
from cases_jump import cells


def press(
    name,
    axis="vsplit",
    *,
    side=1,
    inactive=True,
    part="parent",
    offset=0,
    button=0,
    suffix="M",
    same=False,
    **kwargs,
):
    c = case(name, axis, same=same, **kwargs)
    for path, (module, free) in c["symbols"].items():
        parent = module["children"][0]
        for node, pos in [
            (module, (0, 4)),
            (parent, (1, 11)),
            (parent["children"][0], (2, 11)),
            (parent["children"][1], (5, 11)),
            (free, (8, 3)),
        ]:
            node["selectionRange"] = region(pos, pos)
    return c | dict(
        side=side,
        inactive=inactive,
        part=part,
        offset=offset,
        button=button,
        suffix=suffix,
        move="3j12l",
        other_move="5j9l",
    )


def public():
    for axis in ("split", "vsplit"):
        for side in (0, 1):
            name = f"{axis}-{side}"
            yield press(name, axis, side=side)
            yield press(name + "-active", axis, side=side, inactive=False, part="method")
            yield press(name + "-shared", axis, side=side, same=True)
            yield press(name + "-file", axis, side=side, part="file")
    yield press("last", offset=2)
    yield press("past", offset=3)
    yield press("icon", offset=-2)
    yield press("pad", offset=-1)
    yield press("release", suffix="m")
    yield press("middle", button=1)
    yield press("control", button=16)
    yield press("light", light=True, width=93)
    yield press("marker", width=49, part="marker")
    yield press("cut", width=55, part="method")
    yield press("plain", options="nerd_font=false")
    yield press("wide", offset=1, other=("色", "道具", "変更", "線", "外"))
    yield press("colon", "split", other=("a:b", "Box::Inner", "a::b", "z", "last"))
    yield press("hidden", "split", options="show_directory=false\nshow_file=false")
