"""Filter combinations, grant changes, original ignore rules and checked navigation."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import sys
import time
import tempfile
import json
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_ignored import host, WORK, fixed, verify, require, environment
from reference_ignored import (
    case,
    opened,
    observe,
    key,
    command,
    wait,
    visible,
    rows,
    badges,
    status,
    red,
    PROFILES,
    history,
    picker_history,
    filters,
    saved,
    IGNORE,
    HIDE,
    TOGGLE,
    RESET,
    DOT,
    FLAG,
    GRANT,
    TARGET,
)
from reference_find import PLUGIN, launch, start, end
from live_ignored import begin, close, raw, intact
from reference_click import press
from cases_click import pair

BASE = "red/\n*.lua\n"
GIT = {".git/HEAD": "ref: refs/heads/main\n"}
RULES = {
    "dot-ignore": ({".ignore": BASE + "brush.txt\n"}, 0),
    "nested": ({"cache/.ignore": "brush.txt\n"}, 0),
    "custom": ({".rgignore": "cache/\n"}, 0),
    "gitignore": ({**GIT, ".gitignore": "cache/\n"}, 0),
    "exclude": ({**GIT, ".git/info/exclude": "cache/\n"}, 0),
    "nested-exclude": (
        {"cache/.git/HEAD": GIT[".git/HEAD"], "cache/.git/info/exclude": "brush.txt\n"},
        0,
    ),
    "negated": ({".ignore": BASE + "*.txt\n!brush.txt\n"}, 4),
    "precedence": ({".rgignore": "brush.txt\n", "cache/.ignore": "!brush.txt\n"}, 0),
    "bom": ({"cache/.ignore": "\ufeffbrush.txt\n"}, 0),
    "same-source": ({".ignore": BASE + "brush.txt\n", "cache/.ignore": "!brush.txt\n"}, 4),
    "glob": ({".ignore": BASE + "**/brush.txt\n"}, 0),
    "anchored": ({".ignore": BASE + "/cache/brush.txt\n"}, 0),
}
RAPID = {
    "rapid-reset": (b"\x1bi\x1bh\x1br\x1b[17~", False, False, True),
    "rapid-stack": (b"\x1bi\x1bh\x1br", True, True, False),
    "rapid-reverse": (b"\x1bh\x1bi\x1bi", True, False, True),
    "rapid-return": (b"\x1bi\x1b[17~\x1bi", False, True, True),
}
COMMON = [
    *RULES,
    *RAPID,
    "preview",
    "layered",
    "hidden-first",
    "empty-stack",
    "both-reset",
    "private-recall",
    "limit-resize",
]
INVALID = "no-tag bad-tag wrong-type partial extra follow untagged-hidden".split()
PRIVATE = "state moved-state config moved-config hardlink link directory-link metadata bare binary fifo oversize".split()
STALE = "replace change symlink remove hardlink parent-link private config".split()
PANELS = "reset hidden ignore regex open click edit click-edit".split()
OTHER = "restart flags other-tag masked-hidden masked-ignored masked-literal reset-hidden reset-ignored reset-then-toggle tab alt-h alt-f ctrl-e modified paste help".split()
ALL = (
    COMMON
    + INVALID
    + PRIVATE
    + ["stale-" + k for k in STALE]
    + ["panel-" + k for k in PANELS]
    + OTHER
    + ["short-panel", "added-rule", "added-rule-authorized"]
)


def flag_words(hidden, ignored, regex):
    return [
        s for s, on in (("literal", not regex), ("+hidden", hidden), ("+ignored", ignored)) if on
    ]


def require_view(run, hidden, ignored, regex, count):
    return wait(
        run,
        lambda s: visible(s)
        and status(s) == f"{count} matches"
        and badges(s) == flag_words(hidden, ignored, regex),
    )


def common(exe, vm, name):
    if name == "limit-resize":
        c = case(
            name, initial_hidden=True, initial_ignored=True, initial=False, body="foo.bar\n" * 504
        )
        with opened(exe, c, vm) as (_, run):
            begin(run)
            key(run, DOT)
            label = "500 matches (limit reached)"
            wait(run, lambda s: label in str(s))
            for w, n in [(48, 0), (49, 0), (50, 1), (53, 1), (61, 1), (62, 2), (80, 3)]:
                run("resize-window", "-t", "pilot", "-x", str(w), "-y", "24")
                time.sleep(0.18)
                expected = ["literal", "+hidden", "+ignored"][:n]
                wait(run, lambda s: label in str(s) and badges(s) == expected)
            key(run, "Escape")
            wait(run, lambda s: not visible(s))
        return
    if name == "private-recall":
        # The Rust fixture's XDG home lives under its project. Retain this
        # exposure as a negative control instead of hiding it in normalization.
        from reference_ignored import OLD, NEW

        c = case("draft", IGNORE, "foo.", OLD, NEW, entries=["cobalt"])
        with opened(exe, c, vm) as (root, run):
            begin(run)
            for step in c["steps"]:
                key(run, step)
                if step == OLD:
                    # Rust's parallel walker can put preferences.json first.
                    # Count actual rows rather than parsing a source-only selection.
                    s = wait(
                        run,
                        lambda s: status(s) == ("3 matches" if vm else "4 matches")
                        and sum("ink.txt" in l and "│" in l for l in s) == 3,
                    )
                    require(
                        ("preferences.json" in str(s)) == (not vm), "preference disclosure changed"
                    )
                else:
                    view = observe(run, vm)
            require(view["query"] == "foo." and view["status"] == "4 matches", "draft lost")
            key(run, "Escape")
            wait(run, lambda s: not visible(s))
        return
    rules, count = RULES.get(name, ({}, 0))
    layered = name in ("layered", "hidden-first", "both-reset")
    path = ".cache/brush.txt" if layered else TARGET
    c = case(name, path=path, extra={".ignore": BASE + "cache/\n.cache/\n", **rules})
    with opened(exe, c, vm) as (root, run):
        begin(run)

        def verify_row(hidden, ignored, regex, count):
            v = observe(run, vm)
            expected = f"{count} matches" if count is not None else "Type to search"
            require(
                v["status"] == expected
                and v["badges"] == flag_words(hidden, ignored, regex)
                and len(v["items"]) == (count or 0)
                and v["selected"] == v["items"][:1],
                str(v),
            )

        if name == "empty-stack":
            for k in (HIDE, TOGGLE, IGNORE):
                key(run, k)
            verify_row(True, True, False, None)
            key(run, RESET)
            verify_row(False, False, True, None)
        else:
            key(run, DOT)
            verify_row(False, False, True, count)
            if name in RAPID:
                event, h, i, r = RAPID[name]
                raw(run, event)
                verify_row(h, i, r, (4 if r else 2) if i else 0)
                require(saved(root, vm) == filters(r, h, i), "rapid state lost")
            elif layered:
                first = name == "hidden-first"
                key(run, HIDE if first else IGNORE)
                verify_row(first, not first, True, 0)
                key(run, IGNORE if first else HIDE)
                verify_row(True, True, True, 4)
                key(run, RESET if name == "both-reset" else IGNORE)
                verify_row(name != "both-reset", False, True, 0)
            else:
                if name == "preview":
                    key(run, "F4")
                key(run, IGNORE)
                verify_row(False, True, True, 4)
                key(run, IGNORE)
                verify_row(False, False, True, count)
        key(run, "Escape")
        wait(run, lambda s: not visible(s))


def restart(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        (root / "ink.txt").write_text("start\n")
        (root / ".target").write_text("foo.bar\nfooXbar\n")
        (root / ".ignore").write_text(BASE + ".target\n")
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
                require_view(run, n in (1, 4), n in (2, 4), True, 2 if n == 4 else 0)
                if n == 0:
                    raw(run, b"\x1bi\x1bh")
                    require_view(run, True, True, True, 2)
                if n == 4:
                    key(run, RESET)
                    require_view(run, False, False, True, 0)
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


def flags(exe, vm):
    search = ["--grant-project-search", GRANT]
    grant = [FLAG, GRANT]
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        for bad in [
            grant,
            search + grant + grant,
            search + grant[:-1],
            search + grant[:-1] + ["project_search/Other"],
            search + grant[:-1] + ["other/ProjectSearch"],
            search + grant[:-1] + ["bad"],
        ]:
            result = subprocess.run(
                [exe, "--plugin-host", vm, "--plugin", "project_search.lua", *bad],
                cwd=d,
                env=environment(Path(d)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(
                result.returncode != 0 and b"project" in result.stderr.lower(), str(result.stderr)
            )


def panel(root, run, name, vm, target):
    title = "Project Search Results"
    raw(run, b"\x11")
    wait(run, lambda s: visible(s) and title in s[0])
    changes = {"reset": RESET, "ignore": IGNORE, "hidden": HIDE, "regex": TOGGLE}
    if name in changes:
        key(run, changes[name])
        require_view(
            run,
            name == "hidden",
            name in ("regex", "hidden"),
            name != "regex",
            {"regex": 2, "hidden": 4}.get(name, 0),
        )
        require(title not in rows(run)[0], "ignored snapshot retained")
        close(run)
        return
    key(run, "Escape")
    wait(run, lambda s: not visible(s) and title in s[0])
    if name.endswith("edit"):
        old = target.read_bytes()
        target.write_text("changed\n")
    if name.startswith("click"):
        press(run, 80, pair(1))
    else:
        key(run, "Enter")
    if name.endswith("edit"):
        wait(run, lambda s: "Cannot open result" in s[-1] and "ink.txt" in s[-2])
        require(not history(root, vm), "stale history")
        target.write_bytes(old)
    else:
        wait(run, lambda s: "brush.txt" in s[-2] and "2:3" in s[-2])
    key(run, "q")
    wait(run, lambda s: title not in s[0])


def exercise(exe, vm, name):
    if name == "short-panel":
        c = case(name, initial_ignored=True, initial_hidden=True, both=True)

        def add_panel(root, script, args):
            args.extend(["--grant-project-panel", GRANT])

        with opened(exe, c, vm, modify=add_panel) as (_, run):
            begin(run)
            key(run, DOT)
            require_view(run, True, True, True, 4)
            for w, h in [(100, 10), (110, 12), (184, 10), (185, 10), (110, 13), (80, 10), (48, 10)]:
                run("resize-window", "-t", "pilot", "-x", str(w), "-y", str(h))
                time.sleep(0.18)
                hints = ("alt-i", "alt-h", "alt-r", "f6", "ctrl-s", "ctrl-v", "ctrl-q", "alt-p")
                wait(
                    run,
                    lambda s: len(s) == h
                    and "4 matches" in str(s)
                    and all(hint in str(s).lower() for hint in hints),
                )
            close(run)
        return
    if name in ("added-rule", "added-rule-authorized"):
        allowed = name == "added-rule-authorized"
        c = case(name, initial_ignored=allowed, extra={".ignore": BASE})
        with opened(exe, c, vm) as (root, run):
            begin(run)
            key(run, DOT)
            require_view(run, False, allowed, True, 4)
            (root / "cache/.ignore").write_text("brush.txt\n")
            key(run, "Enter")
            if allowed:
                wait(run, lambda s: "brush.txt" in s[-2] and "2:3" in s[-2])
            else:
                wait(run, lambda s: "Cannot open result" in s[-1] and "ink.txt" in s[-2])
                require(not history(root, vm), "rejected result in history")
        return
    if name in COMMON:
        return common(exe, vm, name)
    if name == "flags":
        return flags(exe, vm)
    if name == "restart":
        return restart(exe, vm)
    hidden = name in PRIVATE or name in ("masked-hidden", "reset-hidden")
    ignored = name in PRIVATE or name in ("masked-ignored", "reset-ignored", "other-tag")
    use_h = name not in ("masked-hidden", "reset-hidden", "alt-h")
    use_i = name not in ("masked-ignored", "reset-ignored")
    use_r = name not in ("masked-literal", "reset-then-toggle")
    c = case(
        name, initial=False if not use_r else None, initial_ignored=ignored, initial_hidden=hidden
    )
    c["files"][".ignore"] += "cache/\nprivate*\n"
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        other = Path(d)

        def setup(root, script, args):
            if name.startswith("panel-"):
                args.extend(["--grant-project-panel", GRANT, "--grant-project-panel-open", GRANT])
            path = root / ".state"
            data = json.loads(path.read_bytes())
            owner = data["owners"]["project_search"]
            if name in INVALID:
                owner.update(filters=filters(True, False, True), project_ignored_command=GRANT)
                if name == "no-tag":
                    del owner["project_ignored_command"]
                if name == "bad-tag":
                    owner["project_ignored_command"] = "bad"
                if name == "wrong-type":
                    owner["filters"]["ignored"] = 1
                if name == "partial":
                    del owner["filters"]["hidden"]
                if name == "untagged-hidden":
                    owner["filters"]["hidden"] = True
                if name in ("extra", "follow"):
                    owner["filters"][name] = True
            if name == "other-tag":
                owner["project_ignored_command"] = "project_search/Other"
            if name in ("state", "moved-state"):
                owner["note"] = DOT
            path.write_text(json.dumps(data))
            if name in ("config", "moved-config", "stale-config"):
                (root / "private.toml").write_text(
                    "wrap=false\n" + ("# foo.bar\n" if name != "stale-config" else "")
                )
                args.extend(["--config", "private.toml"])
            if name in ("link", "directory-link"):
                (other / "outside").write_text(DOT + "\n")
                (root / "private-link").symlink_to(
                    other if name == "directory-link" else other / "outside"
                )
            if name == "hardlink":
                (root / "private-a").write_text(DOT + "\n")
                os.link(root / "private-a", root / "private-b")
            if name == "binary":
                (root / "private-bin").write_bytes(b"foo.bar\0")
            if name == "fifo":
                os.mkfifo(root / "private-pipe")
            if name == "oversize":
                (root / "private-big").write_bytes(b"foo.bar\n" + b"x" * 524288)
            if name in ("metadata", "bare"):
                folder = root / (".git" if name == "metadata" else ".bare")
                folder.mkdir()
                (folder / "private.txt").write_text(DOT + "\n")

        with opened(exe, c, vm, grant=use_i, visibility=use_h, toggle=use_r, modify=setup) as (
            root,
            run,
        ):
            state = root / ".state"
            original = state.read_bytes()
            if name in INVALID:
                command(run, "ProjectSearch")
                wait(
                    run,
                    lambda s: any(
                        k in s[-1].lower() for k in ("failed", "invalid", "unavailable", "denied")
                    ),
                )
                intact(root, run, original)
                return
            begin(run)
            if name.startswith("moved-"):
                p = state if name == "moved-state" else root / "private.toml"
                p.rename(root / "private-old")
                p.write_bytes((root / "private-old").read_bytes())
            if name == "help":
                help = str(rows(run)).lower()
                require(all(k in help for k in ("alt-i", "alt-h", "alt-r", "f6")), "missing hints")
            key(run, DOT)
            if name in PRIVATE:
                s = require_view(run, True, True, True, 4)
                require("brush.txt" in str(s) and "private-" not in str(s), "leaked private row")
                close(run)
                return
            require_view(run, False, False, True, 0)
            if name in ("masked-ignored", "reset-ignored", "other-tag"):
                key(run, HIDE)
                require_view(run, True, False, True, 0)
                if name == "reset-ignored":
                    key(run, RESET)
                    require_view(run, False, False, True, 0)
                require(
                    saved(root, vm) == filters(True, name != "reset-ignored", True),
                    "lost masked ignored flag",
                )
                close(run)
                return
            if name in ("tab", "alt-h", "alt-f", "ctrl-e", "modified", "paste"):
                raw(
                    run,
                    {
                        "tab": b"\x09",
                        "alt-h": b"\x1b[104;3u",
                        "alt-f": b"\x1b[102;3u",
                        "ctrl-e": b"\x05",
                        "modified": b"\x1b[105;5u",
                        "paste": b"\x1b[200~i\x1b[201~",
                    }[name],
                )
                time.sleep(0.22)
                require(
                    not badges(rows(run)) and state.read_bytes() == original, "unexpected access"
                )
                if visible(rows(run)):
                    close(run)
                return
            if name == "reset-then-toggle":
                raw(run, b"\x1b[17~\x1bi")
            else:
                key(run, IGNORE)
            require_view(run, False, True, True, 4)
            require(
                saved(root, vm) == filters(name != "masked-literal", hidden, True),
                "lost stored setting",
            )
            if name == "reset-hidden":
                key(run, RESET)
                require_view(run, False, False, True, 0)
                require(saved(root, vm) == filters(True, True, False), "reset ungranted hidden")
            target = root / TARGET
            if name.startswith("panel-"):
                return panel(root, run, name[6:], vm, target)
            if name.startswith("stale-"):
                action = name[6:]
                before = state.read_bytes()
                if action == "change":
                    target.write_text("modified\n")
                if action in ("replace", "remove", "symlink"):
                    target.rename(other / "old")
                if action == "replace":
                    target.write_text(c["files"][TARGET])
                if action == "symlink":
                    target.symlink_to(other / "old")
                if action == "parent-link":
                    target.parent.rename(other / "dir")
                    target.parent.symlink_to(other / "dir")
                if action == "hardlink":
                    os.link(target, root / "extra")
                if action == "private":
                    state.unlink()
                    state.symlink_to(target)
                if action == "config":
                    config = root / "private.toml"
                    config.unlink()
                    config.symlink_to(target)
                key(run, "Enter")
                intact(root, run, None if action == "private" else before)
                require("Cannot open result" in rows(run)[-1], "stale target accepted")
                if target.is_symlink():
                    target.unlink()
                if action == "change" or not target.exists():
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
