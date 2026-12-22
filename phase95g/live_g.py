"""Probe native colors, keyboard actions, grants, ownership and unsaved text."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_g import (
    WORK,
    install,
    host,
    fixed,
    verify,
    require,
    launch,
    start,
    command,
    keys,
    rows,
    invoke,
    expect,
    send,
    end,
    wait,
    showing,
    dismissed,
)

FILES = {"one.md": "first sample\n", "two.lua": "second sample\n"}
DARK = "48;2;16;16;20m"
LIGHT = "48;2;250;248;247m"


def open_picker(run, name="BufferPicker"):
    title = "Buffers" if name == "BufferPicker" else "Themes"
    command(run, name)
    return wait(run, lambda s: showing(s, title) and any("›" in r for r in s))


def marked(lines, name):
    return any("› " + name in line for line in lines)


def toggle(run):
    open_picker(run)
    keys(run, list("two"))
    wait(
        run,
        lambda s: marked(s, "two.lua")
        and "/ two" in "\n".join(s)
        and "second sample" in "\n".join(s),
    )
    for key, on in [("F4", False), ("M-p", True), ("F4", False)]:
        run("send-keys", "-t", "pilot", key)
        wait(
            run,
            lambda s: showing(s, "Buffers")
            and marked(s, "two.lua")
            and "/ two" in "\n".join(s)
            and ("second sample" in "\n".join(s)) == on,
        )
    keys(run, ["Escape"])
    dismissed(run)
    state = open_picker(run)
    require(sum("first sample" in s for s in state) == 1, "preview setting lost")
    keys(run, ["Escape"])
    dismissed(run)
    expect(run, "plugin-reload buffer_picker", "Loaded buffer_picker")
    open_picker(run)
    wait(run, lambda s: sum("first sample" in r for r in s) == 2)
    keys(run, ["Escape"])
    dismissed(run)


def split(run, vertical):
    open_picker(run)
    keys(run, ["Down"])
    wait(run, lambda s: marked(s, "two.lua"))
    run("send-keys", "-t", "pilot", "C-v" if vertical else "C-s")
    s = wait(run, lambda s: "two.lua" in s[-2] and "[2/2]" in s[-2] and not showing(s, "Buffers"))
    require(
        any("first sample" in r for r in s) and any("second sample" in r for r in s), "lost pane"
    )
    require(
        any("first sample" in r and "second sample" in r for r in s) == vertical, "wrong direction"
    )


def dirty(run):
    send(run, "i雪<Esc>")
    wait(run, lambda s: "[+]" in s[-2])
    open_picker(run)
    wait(run, lambda s: sum("雪first sample" in r for r in s) == 2 and "1 modified" in "\n".join(s))
    keys(run, ["Down", "Enter"])
    wait(run, lambda s: "two.lua" in s[-2])
    open_picker(run)
    wait(
        run,
        lambda s: marked(s, "one.md")
        and "● modified" in "\n".join(s)
        and "雪first sample" in "\n".join(s),
    )
    keys(run, ["Enter"])
    wait(run, lambda s: "one.md" in s[-2] and "[+]" in s[-2])
    send(run, "u")
    wait(run, lambda s: "[+]" not in s[-2] and "first sample" in s[0] and "雪" not in s[0])


def queued(run):
    open_picker(run)
    # The callback cannot consume paste bytes after the decoder reuses its buffer.
    run("send-keys", "-t", "pilot", "F4", "Escape", "[200~two", "Escape", "[201~")
    wait(run, lambda s: marked(s, "two.lua") and "/ two" in "\n".join(s))
    run("send-keys", "-t", "pilot", "F4", "Escape")
    dismissed(run)
    open_picker(run)
    run("send-keys", "-t", "pilot", "F4", "Down", "Enter")
    wait(run, lambda s: "two.lua" in s[-2] and "[+]" not in s[-2] and "second sample" in s[0])


def replace(run):
    command(run, "Replace")
    wait(run, lambda s: showing(s, "Original"))
    run("send-keys", "-t", "pilot", "C-s", "y")
    wait(run, lambda s: showing(s, "Separate"))
    keys(run, ["Escape"])
    wait(run, lambda s: s[-1].strip() == "declined")


REPLACE = """local red=require("red")
red.command{name="Replace",run=function(ctx)
    local p
    p=ctx.ui.picker{title="Original",items={{id="a",label="item"}},
        options={actions={{action="replace",key="Ctrl-s",label="Other"}}},
        action=function()
            p:close()
            local yes=ctx.ui.confirm{title="Separate",message="Accept?"}
            ctx.ui.message(yes and "accepted" or "declined")
        end}
end}
"""


def theme(run):
    def color(expected):
        wait(run, lambda _: expected in rows(run, True)[0])

    color(DARK)
    expect(run, "CurrentTheme", "red.json")
    for final in ("Escape", "Enter"):
        open_picker(run, "ThemeBrowser")
        keys(run, ["Down"])
        wait(run, lambda s: marked(s, "red-light"))
        color(LIGHT)
        keys(run, [final])
        dismissed(run)
        color(DARK if final == "Escape" else LIGHT)
    expect(run, "CurrentTheme", "red-light.json")
    command(run, "bn")
    wait(run, lambda s: "two.lua" in s[-2])
    color(LIGHT)
    open_picker(run, "ThemeBrowser")
    wait(run, lambda s: marked(s, "red-light"))
    keys(run, ["Up", "Enter"])
    dismissed(run)
    color(DARK)
    expect(run, "CurrentTheme", "red.json")


def denied(run):
    expect(run, "BufferPicker", "Warning: BufferPicker: Workspace access denied")
    require("one.md" in rows(run)[-2], "missing grant switched buffer")


def run_case(exe, worker, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for file, text in FILES.items():
            (root / file).write_text(text)
        for owner in ("theme_browser", "buffer_picker"):
            install(root, owner)
        (root / "read.lua").write_text(
            REPLACE
            + 'require("red").command{name="CurrentTheme",run=function(ctx) ctx.ui.message(ctx.config.get("theme")) end}'
        )
        args = [
            "--plugin-host",
            str(worker),
            "--grant-workspace",
            "other/BufferPicker" if name == "denied" else "buffer_picker/BufferPicker",
            *FILES,
        ]
        with launch(exe, root, args) as run:
            start(run)
            for owner in ("read", "theme_browser", "buffer_picker"):
                expect(run, "plugin-load " + owner + ".lua", "Loaded " + owner)
            configs = {p: p.read_bytes() for p in root.rglob("*.toml")}
            if name in ("horizontal", "vertical"):
                split(run, name == "vertical")
            else:
                {
                    "theme": theme,
                    "toggle": toggle,
                    "dirty": dirty,
                    "denied": denied,
                    "queued": queued,
                    "replace": replace,
                }[name](run)
            end(run)
        require({p: p.read_bytes() for p in root.rglob("*.toml")} == configs, "settings changed")
        require(
            all((root / p).read_bytes() == text.encode() for p, text in FILES.items()),
            "implicit save",
        )
    return name


CHECKS = ["theme", "toggle", "dirty", "denied", "horizontal", "vertical", "queued", "replace"]

if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(
                pool.map(lambda n: run_case(host.program(mode), host.worker(mode), n), CHECKS)
            )
        print(mode, results[mode], flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
