"""Cross-check switches, repeated labels, theme settings and display-cell clipping."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_bar import red, PROFILES, compare, record
from cases_bar import case
from verify_bar import host, verify, fixed, WORK


def more():
    for ext in (
        "rs",
        "js",
        "tsx",
        "json",
        "ts",
        "lua",
        "toml",
        "mjs",
        "md",
        "jsx",
        "cjs",
        "lock",
        "fish",
        "zsh",
        "kt",
        "RS",
    ):
        yield case(
            f"extension-{ext}",
            f"src/lib/sample.{ext}",
            light=ext in ("mjs", "lua", "ts", "fish", "RS"),
        )
    yield case("same-name", "left/io.rs", [":bn", ":bp"], other="right/io.rs")
    yield case(
        "file-cache",
        "left/io.rs",
        [":bn", ":bp"],
        options="show_directory=false",
        other="right/io.rs",
    )
    yield case(
        "directory-cache",
        "same/log.rs",
        [":bn", ":bp"],
        options="show_file=false",
        other="same/log.md",
    )
    yield case(
        "empty-cache",
        "one/a.txt",
        [":bn", ":bp"],
        options="show_file=false\nshow_directory=false",
        other="two/b.md",
    )
    yield case("no-nerd-folder", options="show_folder_icon=true\nnerd_font=false")
    yield case(
        "quoted",
        options="""separator = '#' # keep literal
truncate_marker = '>'""",
    )
    yield case("literal-dots", "src/.build/.config")
    yield case("backslash", "models/domain\\cache/part.rs")
    yield case("combining", "étoile/" * 9 + "final.ts", width=49)
    yield case("wide", "雪山/" * 15 + "theme.json", width=49)
    yield case("joined", "👩‍💻design/" * 8 + "preview.lua", width=62)
    yield case("exact-width", "a" * 40 + "/b.rs", width=49)
    yield case("narrow-marker", "a" * 70 + "/end.ts", width=48, options='truncate_marker="« "')
    yield case("blank-marker", "d/" * 14 + "last.rs", width=49, options='truncate_marker=""')
    yield case("plain-folder", "tree/branch/leaf.rs", options='separator=" "')
    yield case("no-separator", options='separator=""')
    yield case("page", "src/input.rs", steps=["18j", "2j", "3k", "gg"])
    yield case("undo", "notes.md", steps=["iabc<Esc>", "u"])
    yield case("restore-line", "src/ui.rs", steps=["31j", ":bn", ":bp"], other="src/tasks.rs")
    yield case(
        "marker-style",
        "a" * 60 + "/folder/end.ts",
        width=51,
        options='separator=" >> "\nshow_folder_icon=true',
        light=True,
    )


def run(exe, vm, cases):
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(lambda c: record(exe, c, vm), cases))


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    cases = list(more())
    results = {}
    expected = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        frames = run(exe, vm, cases)
        if expected is None:
            expected = frames
        compare(expected, frames)
        results[mode] = [c["name"] for c in frames]
        print(mode, len(frames), "additional breadcrumb checks passed", flush=True)
    verify(receipt)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
