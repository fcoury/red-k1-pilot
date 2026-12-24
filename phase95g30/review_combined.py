"""Compare rapid filters and check preservation of permission and row identity."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import sys
import time
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_combined import WORK, host, verify, require, fixed
from reference_combined import (
    case,
    opened,
    COMBINE,
    DOT,
    HIDE,
    IGNORE,
    RESET,
    TOGGLE,
    OLD,
    NEW,
    GRANT,
    FLAG,
    key,
    command,
    rows,
    wait,
    status,
    visible,
    badges,
    filters,
    saved,
    history,
    picker_history,
    frame,
    prompt,
    observe,
    red,
    PROFILES,
    TARGET,
    RULES,
)
from live_combined import (
    E,
    H,
    I,
    R,
    F,
    apply,
    expect,
    begin,
    close,
    raw,
    confirm,
    intact,
    flag_words,
)
from reference_click import press
from cases_click import pair
from reference_find import PLUGIN, launch, start, end

RAPID = [
    E + E,
    E * 3,
    H + E,
    E + H,
    I + E,
    E + I,
    H + E + E,
    I + E + E,
    E + I + E,
    H + I + E,
    E + R + E,
    E + H + R + E,
    E + F + E,
    F + H + E,
    H + E + F,
    I + E + R + H + E,
]
COMMON = [f"burst-{n}" for n in range(len(RAPID))] + [
    "mixed-h",
    "mixed-i",
    "double-h",
    "double-i",
    "no-query",
    "recover",
    "preview",
    "empty-reset",
]
STALE = [
    "stale-" + k for k in "replace edit symlink hardlink parent-link remove config state".split()
]
PRIVATE = [
    "private-" + k
    for k in "state config old-config old-state alias hardlink pipe large binary git bare".split()
]
PANEL = ["panel-" + k for k in "retire reset click open edit click-edit repeated".split()]
KEYS = ["key-" + k for k in "other-case modifier release paste alt tab".split()]
OTHERS = "restart marker-h marker-i no-regex no-open session pre-edit hidden-only ignored-only neither unchanged partial-reset layout layout-light".split()
ALL = COMMON + STALE + PRIVATE + PANEL + KEYS + OTHERS


def common(exe, vm, name):
    h = name in ("mixed-h", "double-h")
    i = name in ("mixed-i", "double-i")
    c = case(name, initial_hidden=h, initial_ignored=i)
    with opened(exe, c, vm) as (root, run):
        begin(run)
        if name in ("no-query", "empty-reset"):
            key(run, COMBINE)
            v = observe(run, vm)
            require(
                v["badges"] == ["+hidden", "+ignored"] and v["status"] == "Type to search",
                "empty toggle",
            )
            if name == "empty-reset":
                key(run, RESET)
                require(
                    observe(run, vm)["badges"] == [] and saved(root, vm) == filters(), "empty reset"
                )
        else:
            if name == "recover":
                key(run, "[")
                require(observe(run, vm)["status"] == "regex error", "invalid regex")
                key(run, COMBINE)
                require(observe(run, vm)["status"] == "regex error", "error erased")
                key(run, RESET)
                key(run, "BSpace")
                observe(run, vm)
            key(run, DOT)
            require(observe(run, vm)["status"] == "0 matches", "initial result")
            if name == "preview":
                key(run, "F4")
            seq = (
                RAPID[int(name.split("-")[1])]
                if name.startswith("burst-")
                else E * 2 if name.startswith("double-") else E
            )
            hidden, ignored, regex = apply(seq, h, i)
            raw(run, seq)
            total = (4 if regex else 2) if hidden and ignored else 0
            expected = filters(regex, hidden, ignored)
            flags = flag_words(hidden, ignored, regex)
            wait(
                run, lambda s: visible(s) and status(s) == f"{total} matches" and badges(s) == flags
            )
            v = observe(run, vm)
            require(
                v["query"] == DOT
                and len(v["items"]) == total
                and v["selected"] == v["items"][:1]
                and v["badges"] == flags,
                str(v),
            )
            require(saved(root, vm) == expected, f"expected {expected}, saved {saved(root,vm)}")
            if name == "preview":
                key(run, "F4")
        key(run, "Escape")
        wait(run, lambda s: not visible(s))
        require(not history(root, vm) and not picker_history(root, vm), "filter committed history")


def restart(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        (root / "ink.txt").write_text("start\n")
        (root / ".target").write_text("foo.bar\nfooXbar\n")
        (root / ".ignore").write_text(RULES + ".target\n")
        for n in range(6):
            args = [
                "--plugin-host",
                str(vm),
                "--plugin",
                "project_search.lua",
                "--plugin-state",
                ".state",
                "--grant-project-search",
                GRANT,
            ]
            if n not in (1, 3):
                args.extend([FLAG, GRANT])
            if n not in (2, 3):
                args.extend(["--grant-project-hidden", GRANT])
            with launch(exe, root, [*args, "ink.txt"]) as run:
                start(run)
                wait(run, lambda s: "Loaded project_search" in s[-1])
                begin(run)
                key(run, DOT)
                wait(
                    run,
                    lambda s: status(s) == ("2 matches" if n == 4 else "0 matches")
                    and badges(s) == flag_words(n in (1, 4), n in (2, 4), True),
                )
                if n < 5:
                    raw(run, E)
                    time.sleep(0.18)
                if n == 0:
                    wait(run, lambda s: status(s) == "2 matches")
                if n == 4:
                    expect(run, False, False)
                close(run)
                end(run)
            state = root / ".state"
            require(
                saved(root, vm) == filters(True, n < 4, n < 4)
                and state.stat().st_mode & 0o077 == 0,
                "restart state",
            )
            if n == 0:
                original = state.read_bytes()
            if n in (1, 2, 3):
                require(original == state.read_bytes(), "masked values rewritten")


def panel(root, run, name, vm, target):
    title = "Project Search Results"
    raw(run, b"\x11")
    wait(run, lambda s: visible(s) and title in s[0])
    if name in ("retire", "reset", "repeated"):
        key(run, RESET if name == "reset" else COMBINE)
        expect(run, False, False)
        require(title not in rows(run)[0], "old panel remained visible")
        if name == "repeated":
            key(run, COMBINE)
            expect(run, True, True)
            require(title not in rows(run)[0], "stale panel revived")
        close(run)
        return
    key(run, "Escape")
    wait(run, lambda s: not visible(s) and title in s[0])
    if name.endswith("edit"):
        before = target.read_bytes()
        target.write_text("changed\n")
    if name.startswith("click"):
        press(run, 80, pair(1))
    else:
        key(run, "Enter")
    if name.endswith("edit"):
        wait(run, lambda s: "Cannot open result" in s[-1] and "ink.txt" in s[-2])
        require(not history(root, vm), "stale panel history")
        target.write_bytes(before)
    else:
        wait(run, lambda s: "brush.txt" in s[-2] and "2:3" in s[-2])
    key(run, "q")
    wait(run, lambda s: title not in s[0])


def exercise(exe, vm, name):
    if name in COMMON:
        return common(exe, vm, name)
    if name == "restart":
        return restart(exe, vm)
    both = name in PANEL or name.startswith("layout")
    h = name not in ("ignored-only", "neither")
    i = name not in ("hidden-only", "neither")
    marker = name in ("marker-h", "marker-i")
    c = case(
        name,
        both=both,
        initial_hidden=marker,
        initial_ignored=marker,
        initial=False if name == "no-regex" else None,
        light=name == "layout-light",
    )
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        other = Path(d)

        def setup(root, script, args):
            if both:
                args.extend(["--grant-project-panel", GRANT, "--grant-project-panel-open", GRANT])
            if name in ("private-config", "private-old-config", "stale-config"):
                (root / ".config").write_text(
                    "wrap=false\n" + ("# foo.bar\n" if name != "stale-config" else "")
                )
                args.extend(["--config", ".config"])
            if name in ("private-state", "private-old-state", "unchanged") or marker:
                path = root / ".state"
                data = json.loads(path.read_bytes())
                owner = data["owners"]["project_search"]
                if marker:
                    owner[
                        (
                            "project_hidden_command"
                            if name == "marker-h"
                            else "project_ignored_command"
                        )
                    ] = "project_search/Other"
                owner["note"] = DOT
                path.write_text(json.dumps(data))
            if name == "private-alias":
                (other / "outside").write_text(DOT + "\n")
                (root / ".other").symlink_to(other, target_is_directory=True)
            if name == "private-hardlink":
                (root / ".secret").write_text(DOT + "\n")
                os.link(root / ".secret", root / ".second")
            if name == "private-pipe":
                os.mkfifo(root / ".pipe")
            if name == "private-large":
                (root / ".large").write_bytes(b"foo.bar\n" + b"x" * 524288)
            if name == "private-binary":
                (root / ".bin").write_bytes(b"foo.bar\0")
            if name in ("private-git", "private-bare"):
                p = root / ("." + name[8:])
                p.mkdir()
                (p / "secret.txt").write_text(DOT + "\n")

        with opened(
            exe,
            c,
            vm,
            modify=setup,
            grant=i,
            visibility=h,
            toggle=name != "no-regex",
            navigate=name != "no-open",
            persist=name != "session",
        ) as (root, run):
            state = root / ".state"
            before = state.read_bytes() if state.exists() else None
            begin(run)
            if name == "pre-edit":
                key(run, COMBINE)
                expect(run, True, True, q="")
            key(run, DOT)
            if name != "pre-edit":
                expect(run, name == "marker-i", name == "marker-h")
            if name in KEYS or not (h and i):
                report = {
                    "key-other-case": b"\x1b[69;5u",
                    "key-modifier": b"\x1b[101;7u",
                    "key-release": b"\x1b[101;5:3u",
                    "key-tab": b"\t",
                    "key-paste": b"\x1b[200~\x05\x1b[201~",
                    "key-alt": b"\x1b[101;3u",
                }.get(name, E + b"\x1b[101;5u")
                raw(run, report)
                time.sleep(0.22)
                require(
                    not badges(rows(run)) and state.read_bytes() == before,
                    "unexpected combined action",
                )
                if visible(rows(run)):
                    close(run)
                return
            if name != "pre-edit":
                key(run, COMBINE)
            if name == "marker-i":
                expect(run, False, False)
                confirm(root, vm, False, False, True)
                close(run)
                return
            expect(run, True, True)
            if name in ("private-old-config", "private-old-state"):
                path = state if name == "private-old-state" else root / ".config"
                target = root / ".old"
                path.rename(target)
                path.write_bytes(target.read_bytes())
                key(run, "x")
                expect(run, True, True, q=DOT + "x")
                key(run, "BSpace")
                expect(run, True, True)
            if name in PRIVATE or name == "unchanged":
                require("brush.txt" in str(rows(run)), "missing authorized match")
                if name == "unchanged":
                    require(
                        json.loads(state.read_bytes())["owners"]["project_search"]["note"] == DOT,
                        "lost unrelated storage",
                    )
            if name == "no-regex":
                confirm(root, vm, True, True, False)
            if name == "no-open":
                raw(run, b"\r\x13\x16")
                time.sleep(0.15)
                expect(run, True, True)
            if name == "session":
                require(not state.exists(), "unexpected persisted change")
            if name == "partial-reset":
                key(run, IGNORE)
                expect(run, True, False)
                key(run, RESET)
                expect(run, False, False)
                confirm(root, vm, False, False, True)
            if name.startswith("layout"):
                for w, height in [
                    (48, 10),
                    (80, 10),
                    (99, 10),
                    (100, 10),
                    (110, 12),
                    (185, 10),
                    (80, 24),
                ]:
                    run("resize-window", "-t", "pilot", "-x", str(w), "-y", str(height))
                    time.sleep(0.18)
                    hints = (
                        "ctrl-e",
                        "alt-h",
                        "alt-i",
                        "alt-r",
                        "f6",
                        "ctrl-s",
                        "ctrl-v",
                        "ctrl-q",
                        "alt-p",
                        "esc",
                    )
                    wait(
                        run,
                        lambda s: len(s) == height
                        and "4 matches" in str(s)
                        and all(t in str(s).lower() for t in hints),
                    )
            target = root / TARGET
            if name in PANEL:
                return panel(root, run, name[6:], vm, target)
            if name in STALE:
                kind = name[6:]
                original = state.read_bytes()
                if kind == "edit":
                    target.write_text("changed\n")
                if kind in ("remove", "replace", "symlink"):
                    target.rename(other / "original")
                if kind == "replace":
                    target.write_text(c["files"][TARGET])
                if kind == "symlink":
                    target.symlink_to(other / "original")
                if kind == "hardlink":
                    os.link(target, root / "other")
                if kind == "parent-link":
                    target.parent.rename(other / "dir")
                    target.parent.symlink_to(other / "dir")
                if kind in ("config", "state"):
                    p = state if kind == "state" else root / ".config"
                    p.unlink()
                    p.symlink_to(target)
                key(run, "Enter")
                intact(root, run, None if kind == "state" else original)
                require("Cannot open result" in rows(run)[-1], "stale target opened")
                if target.is_symlink():
                    target.unlink()
                if kind == "edit" or not target.exists():
                    target.write_text(c["files"][TARGET])
                return
            close(run)


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    require(len(ALL) == len(set(ALL)), "duplicate test")
    results = {}
    for p in PROFILES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results["rust-" + p] = list(pool.map(lambda n: check(red(p), None, n), COMMON))
        print(p, len(COMMON), "Rust controls passed", flush=True)
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "review checks passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
