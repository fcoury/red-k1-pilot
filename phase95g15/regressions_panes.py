"""Cross-check clipping, shared views, edits and independent viewport changes."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panes import WORK, host, verify, fixed
from reference_panes import PROFILES, record, red, compare
from cases_panes import case, FIRST, SECOND, body


def more():
    for i, ext in enumerate(("rs", "json", "js", "lua", "md", "tsx", "toml", "kt", "fish", "txt")):
        yield case(
            "icon-" + ext,
            first="a/file." + ext,
            second="b/b." + ext,
            width=55 + i,
            light=i % 2 == 0,
        )
    for axis in ("split", "vsplit"):
        yield case(axis + "-different", axis, ["2j", "focus", "4j", "focus"])
        yield case(axis + "-eof", axis, ["G", "focus", "focus"])
        yield case(axis + "-long", axis, ["G", "4k", "focus", "G", "focus", ":close"])
        yield case(axis + "-edit", axis, ["i!<Esc>", "u"], same=True)
        yield case(axis + "-switch-back", axis, ["jj", ":bn", ":bp", "focus"])
        yield case(axis + "-same-file", axis, ["focus", ":bn", "focus", ":close"], same=True)
        yield case(axis + "-repeat", axis, ["focus", ":close", ":" + axis + " " + FIRST, ":close"])
        yield case(axis + "-short", axis, ["resize:48:10", "focus", "resize:81:25"])
        yield case(axis + "-disabled", axis, options="enabled=false")
    yield case(
        "same-basename",
        first="same/first/a.rs",
        second="same/second/a.rs",
        steps=["focus", ":close"],
    )
    yield case(
        "suffix",
        first="deep/" * 6 + "model.js",
        second="repo/manual.md",
        width=50,
        options='truncate_marker="··"',
    )
    yield case("components", second="one/deep/two/b.rs", options="show_folder_icon=true")
    yield case(
        "unicode-separator",
        first="src/very-long/display/path/model.rs",
        width=61,
        options='separator="→"',
    )
    yield case(
        "wide-marker", first="資料/" * 6 + "main.rs", width=55, options='truncate_marker="界"'
    )
    yield case("hide-file", options="show_file=false", steps=[":bn", ":bp"])
    yield case("root", first="main.rs", second="lib.rs", steps=["focus", "focus"])
    yield case("empty-dir", first="file.rs", second="lib.rs", options="show_file=false")
    three = case("three", steps=[":bn", "focus", ":bn", "focus", ":bp"])
    three["files"]["other/c.lua"] = body("C")
    yield three


def execute(exe, worker):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda c: record(exe, c, worker), more()))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    checks = {}
    first = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        result = execute(exe, vm)
        if first is None:
            first = result
        compare(first, result)
        checks[mode] = [r["name"] for r in result]
        print(mode, len(result), "additional split comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(checks, indent=2) + "\n")
