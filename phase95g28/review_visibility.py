"""Independently exercise ignore precedence, stale destinations and permission changes."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_visibility import WORK, host, verify, require, fixed, environment
from reference_visibility import (
    case,
    opened,
    observe,
    saved,
    filters,
    red,
    PROFILES,
    command,
    wait,
    key,
    rows,
    visible,
    status,
    history,
    picker_history,
    frame,
    GRANT,
    FLAG,
    DOT,
    HIDE,
    TOGGLE,
    RESET,
    SECRET,
    SOURCE,
)
from reference_find import PLUGIN, launch, start, end
from live_visibility import expect, begin, close, intact, raw

BASE = "red/\n*.lua\n"
HEAD = {".foo/.git/HEAD": "ref: refs/heads/main\n"}
RULES = {
    "higher": ({".ignore": BASE + "child.txt\n", ".foo/.gitignore": "!child.txt\n"}, 0),
    "same": ({".ignore": BASE + "child.txt\n", ".foo/.ignore": "!child.txt\n"}, 4),
    "custom": ({".rgignore": "child.txt\n", ".foo/.ignore": "!child.txt\n"}, 0),
    "negate": ({".rgignore": "child.txt\n", ".foo/.rgignore": "!child.txt\n"}, 4),
    "nested-git": ({**HEAD, ".foo/.git/info/exclude": "child.txt\n"}, 0),
    "bom": ({".foo/.ignore": "\ufeffchild.txt\n"}, 0),
    "bom-root": ({".ignore": "\ufeffchild.txt\n" + BASE}, 0),
    "glob": ({".ignore": BASE + "**/child.txt\n"}, 0),
    "nested": ({".foo/.ignore": "/child.txt\n"}, 0),
    "excluded": ({".ignore": BASE + ".foo/\n", ".foo/.ignore": "!child.txt\n"}, 0),
    "higher-git": (
        {
            ".git/HEAD": HEAD[".foo/.git/HEAD"],
            ".ignore": BASE + "child.txt\n",
            ".foo/.gitignore": "!child.txt\n",
        },
        0,
    ),
}
COMMON = [
    *RULES,
    "multi",
    "hidden-preview",
    "hidden-empty",
    "rapid-reset",
    "rapid-mixed",
    "rapid-reverse",
]
STALE = "edit replace remove hardlink symlink parent directory-link ignore local-ignore git-exclude".split()
EXCLUDED = "state state-moved config config-moved config-visible link linked-dir hardlinked fifo binary oversize metadata bare".split()
INVALID = "untagged bad-marker bad-type follow ignored extra".split()
PANEL = "export-reset export-hide export-regex export-open export-change".split()
OTHER = "restart flags masked-regex masked-burst masked-hidden other-command stale-marker preserve default-no-toggle modified-reset unrelated".split()
ALL = COMMON + ["stale-" + s for s in STALE] + EXCLUDED + INVALID + PANEL + OTHER


def common(exe, vm, name):
    extra, count = RULES.get(name, ({}, 4))
    c = case(name, path=".foo/child.txt", extra=extra)
    with opened(exe, c, vm) as (root, run):
        begin(run)
        key(run, HIDE)
        view = observe(run, vm)
        require(view["badges"] == ["+hidden"], "missing empty badge")
        if name == "hidden-empty":
            key(run, RESET)
            view = observe(run, vm)
            require(not view["badges"] and view["status"] == "Type to search", "empty reset failed")
        elif name == "multi":
            # The Rust walker publishes parallel batches. Validate all items and the selected first row.
            key(run, "f")
            view = observe(run, vm)
            require(
                view["status"] == "5 matches"
                and view["selected"] == view["items"][:1]
                and sorted((row[0], row[-1]) for row in view["items"])
                == sorted(
                    [("ink.txt", "Cobalt leaf")]
                    + [("child.txt", text) for text in ("foo.bar", "Fooxbar", "foo[bar", "Foo.bar")]
                ),
                "multi-file set differs",
            )
        else:
            key(run, DOT)
            view = observe(run, vm)
            require(view["status"] == f"{count} matches" and len(view["items"]) == count, str(view))
            if name == "hidden-preview":
                key(run, "F4")
                key(run, TOGGLE)
                view = observe(run, vm)
                require(
                    view["badges"] == ["literal", "+hidden"] and view["status"] == "2 matches",
                    "preview affected filters",
                )
                key(run, "F4")
            if name.startswith("rapid-"):
                raw(
                    run,
                    {
                        "rapid-reset": b"\x1br\x1b[17~",
                        "rapid-mixed": b"\x1b[17~\x1br\x1bh",
                        "rapid-reverse": b"\x1bh\x1bh",
                    }[name],
                )
                view = observe(run, vm)
                regex = name != "rapid-mixed"
                hidden = name != "rapid-reset"
                require(
                    saved(root, vm) == filters(regex, hidden)
                    and view["status"]
                    == ("0 matches" if not hidden else "4 matches" if regex else "2 matches"),
                    str(view),
                )
        key(run, "Escape")
        wait(run, lambda s: not visible(s))


def restart(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        (root / "ink.txt").write_text("start\n")
        (root / SECRET).write_text("foo.bar\nfooXbar\n")
        (root / ".ignore").write_text(BASE)
        for i in range(4):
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
            if i != 1:
                args.extend([FLAG, GRANT])
            with launch(exe, root, [*args, "ink.txt"]) as run:
                start(run)
                wait(run, lambda s: "Loaded project_search" in s[-1])
                begin(run)
                key(run, DOT)
                expect(run, i == 2, count=2 if i == 2 else 0)
                if i == 0:
                    key(run, HIDE)
                    expect(run, True, count=2)
                if i == 2:
                    key(run, RESET)
                    expect(run, False)
                close(run)
                end(run)
            require(saved(root, vm) == filters(True, i < 2), "incorrect restart state")
            state = root / ".state"
            require(state.stat().st_mode & 0o077 == 0, "non-private preference")
            if i == 0:
                original = state.read_bytes()
            if i == 1:
                require(state.read_bytes() == original, "masked preference changed")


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


def exercise(exe, vm, name):
    if name in COMMON:
        return common(exe, vm, name)
    if name == "restart":
        return restart(exe, vm)
    if name == "flags":
        return flags(exe, vm)
    toggle = name not in ("masked-regex", "masked-burst", "default-no-toggle")
    hidden = name in ("masked-hidden", "other-command", "stale-marker") or name in EXCLUDED
    path = ".foo/child.txt"
    c = case(name, path=path, initial_hidden=hidden, initial=False if not toggle else None)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        outer = Path(d)

        def setup(root, script, args):
            if name in PANEL:
                args.extend(["--grant-project-panel", GRANT, "--grant-project-panel-open", GRANT])
            data = json.loads((root / ".state").read_bytes())
            owner = data["owners"]["project_search"]
            if name in INVALID:
                owner.update(filters=filters(True, True), project_hidden_command=GRANT)
                if name == "untagged":
                    del owner["project_hidden_command"]
                elif name == "bad-marker":
                    owner["project_hidden_command"] = False
                elif name == "bad-type":
                    owner["filters"]["hidden"] = 1
                else:
                    owner["filters"][name] = True
            if name in ("other-command", "stale-marker"):
                owner["project_hidden_command"] = "project_search/Other"
            if name in ("state", "state-moved", "preserve"):
                owner["note"] = "foo.bar"
            (root / ".state").write_text(json.dumps(data))
            if name.startswith("config"):
                target = "config.toml" if name == "config-visible" else ".config"
                (root / target).write_text("# foo.bar\nwrap=false\n")
                args.extend(["--config", target])
            if name in ("link", "linked-dir"):
                (outer / "outside").write_text(DOT + "\n")
                (root / ".link").symlink_to(outer if name == "linked-dir" else outer / "outside")
            if name == "hardlinked":
                (root / ".hard").write_text(DOT + "\n")
                os.link(root / ".hard", root / ".alias")
            if name == "fifo":
                os.mkfifo(root / ".pipe")
            if name == "binary":
                (root / ".bin").write_bytes(b"foo.bar\0")
            if name == "oversize":
                (root / ".large").write_bytes(b"foo.bar\n" + b"x" * 524288)
            if name in ("metadata", "bare"):
                folder = root / (".GIT" if name == "metadata" else ".BARE")
                folder.mkdir()
                (folder / "hidden.txt").write_text(DOT + "\n")

        with opened(
            exe,
            c,
            vm,
            modify=setup,
            toggle=toggle,
            grant=name not in ("masked-hidden", "config-visible"),
            navigate=name != "config-visible",
        ) as (root, run):
            state = root / ".state"
            original = state.read_bytes()
            if name in INVALID:
                command(run, "ProjectSearch")
                wait(
                    run,
                    lambda s: any(
                        n in s[-1].lower() for n in ("failed", "invalid", "unavailable", "denied")
                    ),
                )
                intact(root, run, original)
                return
            begin(run)
            if name in ("config-moved", "state-moved"):
                p = root / (".config" if name == "config-moved" else ".state")
                p.rename(root / ".old")
                p.write_bytes((root / ".old").read_bytes())
            key(run, DOT)
            if name in EXCLUDED:
                allowed = name != "config-visible"
                s = expect(run, allowed)
                require(not allowed or "child.txt" in str(s), "wrong target")
                close(run)
                return
            expect(run, False)
            if name == "default-no-toggle":
                key(run, RESET)
                wait(run, lambda s: saved(root, vm) == filters() and status(s) == "0 matches")
                close(run)
                return
            if name in ("masked-hidden", "other-command", "stale-marker"):
                if name != "other-command":
                    key(run, TOGGLE)
                    expect(run, False, False)
                    require(
                        saved(root, vm) == filters(False, True), "literal changed masked hidden"
                    )
                close(run)
                if name == "other-command":
                    intact(root, run, original)
                return
            if name == "masked-burst":
                raw(run, b"\x1b[17~\x1bh")
            else:
                key(run, HIDE)
            expect(run, True)
            if name in ("masked-regex", "masked-burst"):
                require(
                    saved(root, vm) == filters(name == "masked-burst", True), "masked regex changed"
                )
                key(run, RESET)
                expect(run, False)
                require(saved(root, vm) == filters(), "reset did not force regex")
            if name == "modified-reset":
                raw(run, b"\x1b[57369;3u")
                time.sleep(0.2)
                expect(run, True)
            if name == "unrelated":
                raw(run, b"\x1b[105;3u\x1b[102;3u\x05")
                time.sleep(0.2)
                expect(run, True)
            if name == "preserve":
                require(
                    json.loads(state.read_bytes())["owners"]["project_search"]["note"] == DOT,
                    "lost unrelated storage",
                )
            target = root / path
            if name.startswith("stale-"):
                kind = name[6:]
                before = state.read_bytes()
                if kind == "edit":
                    target.write_text("changed\n")
                if kind in ("remove", "replace", "symlink"):
                    target.rename(outer / "original")
                if kind == "replace":
                    target.write_text(c["files"][path])
                if kind == "symlink":
                    target.symlink_to(outer / "original")
                if kind == "hardlink":
                    os.link(target, root / ".second")
                if kind in ("parent", "directory-link"):
                    target.parent.rename(outer / "old-dir")
                    if kind == "directory-link":
                        target.parent.symlink_to(outer / "old-dir")
                    else:
                        target.parent.mkdir()
                        (outer / "old-dir" / target.name).rename(target)
                if kind == "ignore":
                    (root / ".ignore").write_text(BASE + "child.txt\n")
                if kind == "local-ignore":
                    (target.parent / ".ignore").write_text("\ufeffchild.txt\n")
                if kind == "git-exclude":
                    info = target.parent / ".git/info"
                    info.mkdir(parents=True)
                    (info / "exclude").write_text("child.txt\n")
                key(run, "Enter")
                intact(root, run, before)
                require("Cannot open result" in rows(run)[-1], "changed target opened")
                if target.is_symlink():
                    target.unlink()
                if not target.exists():
                    target.write_text(c["files"][path])
                if kind == "edit":
                    target.write_text(c["files"][path])
                if kind == "ignore":
                    (root / ".ignore").write_text(BASE)
                return
            if name in PANEL:
                title = "Project Search Results"
                raw(run, b"\x11")
                wait(run, lambda s: title in s[0] and visible(s))
                if name in ("export-open", "export-change"):
                    key(run, "Escape")
                    wait(run, lambda s: title in s[0] and not visible(s))
                    if name == "export-change":
                        target.write_text("changed\n")
                    key(run, "Enter")
                    if name == "export-change":
                        wait(run, lambda s: "Cannot open result" in s[-1] and "ink.txt" in s[-2])
                        target.write_text(c["files"][path])
                    else:
                        wait(run, lambda s: "child.txt" in s[-2] and "2:3" in s[-2])
                    key(run, "q")
                    wait(run, lambda s: title not in s[0])
                    return
                key(run, {"export-reset": RESET, "export-hide": HIDE, "export-regex": TOGGLE}[name])
                expect(run, name == "export-regex", name != "export-regex")
                require(title not in rows(run)[0], "stale panel visible")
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
