"""Visible split-pane journeys. Inputs are normal keys, commands, focus or resize."""

FIRST = "lib/a.rs"
SECOND = "docs/b.md"


def body(letter):
    return "".join(f"{letter}_{i:02d}\n" for i in range(1, 46))


def case(
    name,
    axis="vsplit",
    steps=(),
    first=FIRST,
    second=SECOND,
    *,
    width=80,
    options="",
    light=False,
    same=False,
):
    files = {first: body("A"), second: body("B")}
    cfg = 'theme = "red-light.json"\n' if light else ""
    if options:
        cfg += "[plugin_config.barbecue]\n" + options + "\n"
    command = ":" + axis + ("" if same else " " + second)
    return dict(name=name, files=files, steps=[command, *steps], settings=cfg, width=width)


def public():
    for axis in ("split", "vsplit"):
        yield case(axis, axis, ["focus", "focus"])
        yield case(axis + "-shared", axis, ["2j", "focus"], same=True)
        yield case(axis + "-close", axis, [":close"])
        yield case(axis + "-close-other", axis, ["focus", ":close"])
        yield case(axis + "-buffers", axis, [":bn", ":bp"])
        yield case(axis + "-light", axis, light=True)
        yield case(
            axis + "-blank",
            axis,
            options="show_directory=false\nshow_file=false\nshow_symbols=false",
        )
    yield case("plain", options="nerd_font=false")
    yield case("compact", options='show_directory=false\nseparator=">"')
    yield case("odd", width=83)
    yield case(
        "clipped",
        first="path/to/deep/branch/" * 3 + "item.rs",
        second="other/place/" * 3 + "file.md",
        width=60,
    )
    yield case("same-name", first="one/model.rs", second="two/model.rs")
    yield case(
        "marker",
        first="source/" * 6 + "a.rs",
        second="docs/" * 6 + "b.md",
        options='truncate_marker="..."',
        width=49,
    )
    yield case("unicode", first="文件/用户.rs", second="gui/café.md", width=68)
    yield case("resize", steps=["resize:55:18", "resize:94:27"], first="long/" * 7 + "a.rs")
    yield case("resize-stacked", "split", ["resize:65:17", "resize:82:25"])
    yield case("repeat", steps=[":close", ":split " + SECOND, "focus", ":close"])
