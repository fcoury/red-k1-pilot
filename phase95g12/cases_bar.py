"""Startup paths and options for Red's file breadcrumb fallback."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/barbecue.lua"
BODY = "".join(f"let item_{i:02d} = {i};\n" for i in range(1, 46))
LIGHT = 'theme = "red-light.json"\n'


def case(
    name,
    path="src/view/model.rs",
    steps=(),
    options="",
    light=False,
    other=None,
    width=80,
    doc=BODY,
):
    settings = LIGHT if light else ""
    if options:
        settings += "[plugin_config.barbecue]\n" + options + "\n"
    files = {path: doc} if path else {}
    if other:
        files[other] = "// another file\n" + BODY
    return dict(name=name, files=files, steps=list(steps), settings=settings, width=width)


def public():
    yield case("nested", steps=["j", "lh", "5j"])
    yield case("root", "file.txt")
    yield case("tab", "scripts/task.lua", steps=["iX<Esc>", "u"])
    yield case("switch", "lib/x.rs", [":bn", ":bp"], other="docs/readme.md")
    yield case("light", "scripts/data.json", light=True)
    yield case("plain", options="nerd_font=false")
    yield case("folders", options="show_folder_icon=true")
    yield case("file-only", options="show_directory=false")
    yield case("directories", options="show_file=false")
    yield case("blank", options="show_directory=false\nshow_file=false")
    yield case("disabled", options="enabled=false")
    yield case("separator", options='separator="▸"')
    yield case("configured", "tools/build.sh", options='separator="/"\nshow_symbols=false')
    yield case("unnamed", None, doc="")
    yield case("spaces", "two words/hello world.ts")
    yield case("unicode", "café/雪/文書.toml")
    yield case("narrow", "long-folder/" * 6 + "hello.rs", width=51)
    yield case("marker", "nested/" * 13 + "View.tsx", options='truncate_marker="..."', width=60)
    yield case("scroll", steps=["31j", "G", "gg"])
    yield case(
        "light-folders",
        "lib/foo/bar.js",
        light=True,
        options='show_folder_icon=true\nseparator=">"',
    )


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        names = [
            rng.choice(["menu", "actions", "editor", "model", "schema", "filter"])
            for _ in range(rng.randint(0, 6))
        ]
        ext = rng.choice(
            [
                "md",
                "js",
                "ts",
                "toml",
                "rs",
                "kt",
                "json",
                "cjs",
                "tsx",
                "txt",
                "lock",
                "jsx",
                "sh",
                "lua",
            ]
        )
        path = "/".join([*names, f"part-{i}.{ext}"])
        yield case(
            f"trail-{i}",
            path,
            options=rng.choice(
                [
                    "",
                    "nerd_font=false",
                    "show_folder_icon=true",
                    'separator="/"',
                    "show_directory=false",
                    "show_symbols=false",
                ]
            ),
            light=rng.choice([True, False]),
            width=rng.choice([52, 65, 80]),
        )
