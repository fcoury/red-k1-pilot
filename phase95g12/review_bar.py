"""Reproduce the independent breadcrumb review in original and candidate terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_bar import (
    WORK,
    PLUGIN,
    PROFILES,
    red,
    opened,
    install,
    launch,
    start,
    end,
    keys,
    command,
    rows,
    wait,
    send,
    stable,
    bar_style,
    record,
)
from cases_bar import case, BODY
from verify_bar import fixed, verify, host, require

TESTS = [
    "split",
    "vsplit",
    "split-focus",
    "vsplit-other",
    "split-repeat",
    "view-top",
    "view-disabled",
    "ligature",
    "exact-width",
    "header",
    "quoted",
    "escape",
    "deep",
    "theme",
    "deferred",
    "save-as",
    "save-no-symbols",
]


def layouts(exe, vm, name):
    c = case(name, "src/a.rs", options="enabled=false" if name == "view-disabled" else "")
    c["files"]["other.rs"] = BODY
    with opened(exe, c, vm) as (root, run):
        if name != "view-disabled":
            wait(run, lambda s: "a.rs" in s[0])
        if name.startswith("view"):
            send(run, "G")
            wait(run, lambda s: s[-2].endswith(" 45:1"))
            send(run, "4k")
            wait(run, lambda s: s[-2].endswith(" 41:1"))
            command(run, "bn")
            wait(run, lambda s: "other.rs" in s[-2])
            command(run, "bp")
            wait(run, lambda s: "a.rs" in s[-2] and s[-2].endswith(" 41:1"))
            out = stable(run, c)
            require(
                out["body"][0].startswith("24 " if name == "view-disabled" else "25 ")
                and out["body"][-1].startswith("45 "),
                "incorrect viewport",
            )
            return
        for _ in range(3 if name == "split-repeat" else 1):
            cmd = "vsplit" if name.startswith("vsplit") else "split"
            other = name in ("vsplit-other", "split-focus")
            command(run, cmd + (" other.rs" if other else ""))
            wait(run, lambda s: sum(r.count("item_01") for r in s) >= 2)
            if vm:
                require("a.rs" not in rows(run)[0], "bar on split")
            if name == "split-focus":
                run("send-keys", "-t", "pilot", "C-w", "w")
                wait(run, lambda s: "a.rs" in s[-2])
            command(run, "close")
            target = "other.rs" if name == "split-focus" else "a.rs"
            wait(
                run,
                lambda s: target in s[0]
                and target in s[-2]
                and "item_01" in s[1]
                and "item_21" in s[21],
            )


def themes(exe, vm, deferred):
    c = case("theme", "src/colors.js", options="" if deferred else "show_symbols=false")
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = install(root, c, vm)
        path = PLUGIN.parent / "theme_browser.lua"
        if vm:
            (root / "colors.lua").write_bytes(path.read_bytes())
            args += ["--plugin", "colors.lua"]
        else:
            (root / "red/plugins/colors.lua").write_bytes(path.read_bytes())
            cfg += '\ncolors="colors.lua"'
        with launch(exe, root, [*args, *c["files"]], settings=cfg) as run:
            start(run)
            dark = [203, 203, 65]
            light = dark if deferred else [102, 102, 32]

            def palette(bg, icon):
                def matched(s):
                    trail = bar_style(rows(run, True)[0])
                    return any(
                        fg == icon and background == bg for _, fg, background in trail["colors"]
                    )

                wait(run, matched)

            palette([16, 16, 20], dark)
            if vm:
                wait(run, lambda s: "Loaded colors" in s[-1])
            for key in ("Escape", "Enter"):
                command(run, "ThemeBrowser")
                wait(run, lambda s: any("Themes" in r for r in s))
                keys(run, ["Down"])
                wait(run, lambda s: any("›" in r and "red-light" in r for r in s))
                palette([250, 248, 247], light)
                keys(run, [key])
                wait(run, lambda s: not any("Themes" in r for r in s))
                if key == "Escape":
                    palette([16, 16, 20], dark)
                else:
                    palette([250, 248, 247], light)
            end(run)


def check(exe, vm, name):
    if "split" in name or name.startswith("view"):
        layouts(exe, vm, name)
    elif name in ("theme", "deferred"):
        themes(exe, vm, name == "deferred")
    elif name in ("save-as", "save-no-symbols"):
        c = case(name, "a.rs", options="" if name == "save-as" else "show_symbols=false")
        with opened(exe, c, vm) as (root, run):
            wait(run, lambda s: "a.rs" in s[0])
            command(run, "w new.lua")
            wait(run, lambda s: "new.lua" in s[-2])
            send(run, "j")
            target = "a.rs" if not vm and name == "save-as" else "new.lua"
            wait(run, lambda s: target in s[0] and s[-2].endswith(" 2:1"))
            require((root / "new.lua").read_bytes() == BODY.encode(), "saved content")
            return target
    elif name == "deep":
        c = case(name, "x/" * 256 + "file.rs", options="show_directory=false")
        with opened(exe, c, vm) as (_, run):
            wait(run, lambda s: s[0] == " file.rs")
    else:
        if name == "ligature":
            c = case(name, "لا/x.rs")
        if name == "exact-width":
            c = case(name, "لا" + "x" * 39 + "/x.rs", width=49)
        if name == "escape":
            c = case(name, "lib/one.rs", options=r'separator="\U0000003E"')
        if name in ("header", "quoted"):
            section = (
                "[ plugin_config . barbecue ]"
                if name == "header"
                else """['plugin_config'."barbecue"]"""
            )
            c = case(name) | dict(settings=section + "\nshow_directory=false\n")
        label = record(exe, c, vm)["frames"][0]["trail"]["text"]
        require(
            label
            == {
                "ligature": "ل   x.rs",
                "exact-width": "لا" + "x" * 38 + "   x.rs",
                "header": " model.rs",
                "quoted": " model.rs",
                "escape": "lib >  one.rs",
            }[name],
            (name, label),
        )
    return "passed"


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            checks = list(pool.map(lambda n: check(exe, vm, n), TESTS))
        results[mode] = dict(zip(TESTS, checks, strict=True))
        print(mode, len(checks), "review outcomes checked", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
