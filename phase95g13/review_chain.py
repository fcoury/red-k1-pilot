"""Confirm save and modal theme behavior on the original and reviewed binaries."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_chain import (
    WORK,
    PLUGIN,
    PROFILES,
    red,
    request,
    respond,
    opened,
    pair,
    command,
    keys,
    wait,
    rows,
    send,
    install,
    launch,
    start,
    end,
    bar_style,
    stable,
)
from cases_chain import case, tree, sym, PATH
from verify_chain import fixed, verify, host, require

CASES = [
    "save",
    "save-error",
    "quoted",
    "spaced",
    "theme",
    "theme-pending",
    "theme-edited",
    "theme-empty",
    "theme-cached",
]


def initial(root, run, c):
    pair(root, run, c)
    for i in range(2):
        respond(root, i, result=tree())
    wait(run, lambda s: s[0].endswith(" paint"))


def save(exe, vm, name):
    c = case(name)
    with opened(exe, c, vm) as (root, run):
        initial(root, run, c)
        send(run, "2j8l")
        wait(run, lambda s: s[0].endswith(" draw"))
        command(run, "w")
        request(root, run, 2)
        require(stable(run, c)["trail"]["text"].endswith(" draw"), "same-file save lost the trail")
        send(run, "3j")
        wait(run, lambda s: s[-2].endswith(" 6:9"))
        require(stable(run, c)["trail"]["text"].endswith(" draw"), "deferral lost")
        if name == "save-error":
            respond(root, 2, error=dict(code=-32000, message="not ready"))
            wait(run, lambda s: (root / "sent-2").exists())
            require(
                stable(run, c)["trail"]["text"].endswith(" draw"), "failed update replaced trail"
            )
        else:
            respond(root, 2, result=[sym("new")])
            wait(run, lambda s: s[0].endswith(" new"))


def settings(exe, vm, name):
    header = (
        '[plugin_config."barbecue".icons.overrides]'
        if name == "quoted"
        else "[ plugin_config . barbecue . icons . overrides ]"
    )
    c = case(name) | dict(settings=header + '\nmodule="P"\nmethod="M"\n')
    with opened(exe, c, vm) as (root, run):
        initial(root, run, c)
        send(run, "2j8l")
        wait(run, lambda s: "P paint" in s[0] and s[0].endswith("M draw"))


def theme(exe, vm, name):
    c = case(name)
    if name == "theme-cached":
        c["files"]["src/other.rs"] = c["files"][PATH]
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, flags = install(root, c, vm)
        source = (PLUGIN.parent / "theme_browser.lua").read_bytes()
        if vm:
            (root / "colors.lua").write_bytes(source)
            flags[:0] = ["--plugin", "colors.lua"]
        else:
            (root / "red/plugins/colors.lua").write_bytes(source)
            cfg += '\ncolors="colors.lua"'
        with launch(
            exe,
            root,
            flags + list(c["files"]),
            settings=cfg,
            server=None if vm else root / "fixture",
        ) as run:
            start(run)
            pair(root, run, c)
            if name != "theme-pending":
                for i in range(2):
                    respond(root, i, result=[] if name == "theme-empty" else tree())
                if name == "theme-empty":
                    wait(run, lambda s: (root / "sent-1").exists())
                    time.sleep(0.25)
                else:
                    wait(run, lambda s: s[0].endswith(" paint"))
            if name == "theme-edited":
                send(run, "iZ<Esc>")
                request(root, run, 2)
            if name == "theme-cached":
                command(run, "bn")
                request(root, run, 2, "src/other.rs")
                time.sleep(0.23)
                for i in range(2, len(list(root.glob("request-*")))):
                    respond(root, i, result=[sym("second")])
                wait(run, lambda s: s[0].endswith(" second"))
                command(run, "bp")
                wait(run, lambda s: s[0].endswith(" paint"))
            dark = [222, 165, 132]
            light = [111, 82, 66]
            pending = name in ("theme-edited", "theme-pending")

            def palette(bg, icon):
                def match(s):
                    colors = bar_style(rows(run, True)[0])["colors"]
                    return any(fg == icon and b == bg for _, fg, b, _ in colors)

                wait(run, match)

            palette([16, 16, 20], dark)
            command(run, "ThemeBrowser")
            wait(run, lambda s: "Themes" in str(s))
            keys(run, ["Down"])
            wait(run, lambda s: any("›" in r and "red-light" in r for r in s))
            palette([250, 248, 247], dark if pending else light)
            keys(run, ["Enter"])
            wait(run, lambda s: "Themes" not in str(s))
            palette([250, 248, 247], dark if pending else light)
            if pending:
                time.sleep(0.18)
                for n in range(
                    2 if name == "theme-edited" else 0, len(list(root.glob("request-*")))
                ):
                    respond(root, n, result=[sym("fresh")])
                wait(run, lambda s: s[0].endswith(" fresh"))
                palette([250, 248, 247], light)
            end(run)


def check(exe, vm, name):
    try:
        if name.startswith("theme"):
            theme(exe, vm, name)
        elif name.startswith("save"):
            save(exe, vm, name)
        else:
            settings(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(name) from exc
    return name


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    results = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            results[mode] = list(pool.map(lambda n: check(exe, vm, n), CASES))
        print(mode, len(CASES), "review outcomes passed", flush=True)
    verify(receipt)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
