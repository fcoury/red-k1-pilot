"""Inputs for the unchanged Red plugins. Both hosts use identical guest files."""

from pathlib import Path
import random
import shutil
import tomllib

PLUGINS = Path(__file__).resolve().parents[1] / "reference/plugins"
ENTRIES = tomllib.loads((PLUGINS.parent / "default_config.toml").read_text())["plugins"]


def install(root, owner):
    entry = ENTRIES[owner]
    shutil.copyfile(PLUGINS / entry, root / entry)
    shutil.copytree(PLUGINS / owner, root / owner)
    return entry


def case(name, keys, target, final, second="two.lua", content="second sample", themes=False):
    files = {"one.md": "first sample\n", second: content + "\n"}
    owner, command = (
        ("theme_browser", "ThemeBrowser") if themes else ("buffer_picker", "BufferPicker")
    )
    placeholder = "Filter themes" if themes else "Search open buffers…"

    def frame(index, query):
        selected = (
            (["red", "red-light"] if themes else list(files))[index] if index is not None else None
        )
        preview = None if themes or not selected else files[selected].strip()
        return dict(selected=selected, query=query, preview=preview)

    query = ""
    for key in keys:
        if len(key) == 1:
            query += key
        elif key == "Backspace":
            query = query[:-1]
    return dict(
        name=name,
        owner=owner,
        command=command,
        files=files,
        keys=keys,
        final=final,
        title="Themes" if themes else "Buffers",
        initial=frame(0, placeholder),
        filtered=frame(target, query or placeholder),
    )


def public():
    yield case("filter", list("two"), 1, "Enter")
    yield case("next", ["Down"], 1, "Enter")
    yield case("cancel", ["Down"], 1, "Escape")
    yield case("back", ["Down", "Up"], 0, "Enter")
    yield case("empty", list("zzzz"), None, "Escape")
    yield case("retype", [*"twoz", "Backspace"], 1, "Enter")
    yield case("unicode", list("moon"), 1, "Enter", "moon.lua", "café 界")
    yield case("theme-preview", ["Down"], 1, "Escape", themes=True)
    yield case("theme-commit", list("red-light"), 1, "Enter", themes=True)
    yield case("theme-restore", ["Down", "Up"], 0, "Enter", themes=True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(24):
        stem = "file" + format(rng.getrandbits(32), "08x")
        keys = rng.choice([list(stem), ["Down"], list(stem) + ["z", "Backspace"]])
        yield case(
            f"bundle-{i}",
            keys,
            1,
            rng.choice(["Enter", "Escape"]),
            stem + ".lua",
            rng.choice(["日本語", "ação", "red", "🌙"]) + " " + stem,
        )
