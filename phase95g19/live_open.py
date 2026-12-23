"""Attempt forged openings, cancellation and path replacement in actual terminals."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_open import WORK, ROOT, fixed, host, verify, require
from reference_open import (
    GRANT,
    SOURCE,
    choose,
    opened,
    history,
    send,
    command,
    wait,
    rows,
    visible,
    keys,
    capture,
    replace,
)
from cases_open import journey, TARGET, WORD

BAD = "command handle seq request_id index negative float huge boolean column line direction no-direction encoding relative alias foreign row-id extra extra-location effect nested history missing no-history crash orphan".split()
STALE = "changed other-line removed replacement hardlink symlink parent parent-link ignore nested-ignore excluded private config case-rename".split()
DELAYED = ["late-" + n for n in STALE if n not in ("private", "config", "case-rename")]
HOLD = "escape ctrl-c typeahead timeout duplicate resize".split()
EARLY = "query timer first result".split()
LIFE = "search-only empty miss invalid clear repeated reload dirty-source dirty-target dirty-current stale-buffer undo switch nonpersistent no-match-later bad-state busy-retry file-state state-alias".split()
ALL = BAD + STALE + DELAYED + HOLD + EARLY + LIFE


def intercept(root, args, vm, scenario):
    relay = root / ".relay"
    relay.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_open.py").read_text()
    )
    relay.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(worker=str(vm), name=scenario)))
    args[1] = str(relay)


def selections(root):
    answers = []
    for line in (root / ".trace").read_text().splitlines():
        _, message = json.loads(line)
        value = message.get("response", {}).get("value")
        if isinstance(value, dict) and value.get("kind") == "select":
            answers.append(value)
    return answers


def returned(run):
    return wait(run, lambda s: not visible(s) and "NORMAL" in s[-2], seconds=8)


def unchanged(root, run):
    returned(run)
    time.sleep(0.1)
    screen = rows(run)
    require(
        "ink.txt" in screen[-2] and "1:1" in screen[-2] and "[+]" not in screen[-2],
        f"moved {screen[-2:]}",
    )
    require("FORGED" not in str(screen) and "outside-marker" not in str(screen), "payload exposed")
    require(not history(root, True), "unwanted history")


def success(root, run, expect="2:4", persist=True):
    wait(run, lambda s: not visible(s) and "blue.txt" in s[-2] and s[-2].endswith(" " + expect))
    require(history(root, True) == ([WORD] if persist else []), "wrong history")
    require("[+]" not in rows(run)[-2], "unwanted edit")


@contextmanager
def change(root, outer, kind):
    p = root / TARGET
    saved = p.read_bytes()
    backup = root / ".old"
    protected = outer / "outside.txt"
    protected.write_text("outside-marker\n")
    if kind == "changed":
        p.write_text("start\n   tampered opens\nend\n")
    elif kind == "other-line":
        p.write_bytes(saved.replace(b"end", b"fin"))
    elif kind == "removed":
        p.rename(backup)
    elif kind == "replacement":
        p.rename(backup)
        p.write_bytes(saved)
    elif kind == "hardlink":
        os.link(p, root / ".link")
    elif kind == "symlink":
        p.rename(backup)
        p.symlink_to(protected)
    elif kind in ("parent", "parent-link"):
        p.parent.rename(backup)
        if kind == "parent":
            p.parent.mkdir()
            (backup / p.name).rename(p)
        else:
            p.parent.symlink_to(backup, target_is_directory=True)
    elif kind in ("ignore", "nested-ignore", "excluded"):
        where = {
            "ignore": ".ignore",
            "nested-ignore": "lib/.rgignore",
            "excluded": ".git/info/exclude",
        }[kind]
        path = root / where
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("blue.txt\n")
    elif kind == "private":
        p.rename(backup)
        (root / ".state").rename(p)
    elif kind == "config":
        p.rename(backup)
        (root / "red/config.toml").rename(p)
    elif kind == "case-rename":
        p.rename(p.with_name("Blue.txt"))
    else:
        raise ValueError(kind)
    try:
        yield
    finally:
        if kind == "parent-link":
            p.parent.unlink()
        if not p.parent.exists():
            backup.rename(p.parent)
        if kind == "symlink":
            p.unlink()
        if kind == "case-rename":
            p.with_name("Blue.txt").rename(p)
        if backup.is_file():
            backup.replace(p)
        if not p.exists() or p.read_bytes() != saved:
            p.write_bytes(saved)
        require(protected.read_text() == "outside-marker\n", "external path modified")


def relay_case(root, run, c, name, outer):
    if name in EARLY:
        command(run, "ProjectSearch")
        capture(run, "")
        send(run, WORD)
        wait(run, lambda s: (root / ".waiting").exists())
        keys(run, ["Enter"])
        time.sleep(0.1)
        (root / ".release").touch()
        capture(run, WORD)
        require(not selections(root), "accepted before ready")
        keys(run, ["Enter"])
        success(root, run)
        return
    choose(run, c)
    if name in STALE:
        with change(root, outer, name):
            keys(run, ["Enter"])
            unchanged(root, run)
            require("Cannot open result" in rows(run)[-1], "no stale target notice")
        return
    keys(run, ["Enter"])
    if name in BAD:
        unchanged(root, run)
        require("failed" in rows(run)[-1].lower(), "forged action was not rejected")
        return
    wait(run, lambda s: (root / ".waiting").exists())
    if name in DELAYED:
        with change(root, outer, name[5:]):
            (root / ".release").touch()
            unchanged(root, run)
        return
    if name == "timeout":
        unchanged(root, run)
        return
    if name == "escape":
        keys(run, ["Escape"])
    elif name == "ctrl-c":
        keys(run, ["C-c"])
    elif name == "typeahead":
        send(run, "iFORGED<Esc>")
    elif name == "duplicate":
        keys(run, ["Enter", "Down", "Enter"])
    elif name == "resize":
        run("resize-window", "-t", "pilot", "-x", "97", "-y", "29")
    time.sleep(0.17)
    (root / ".release").touch()
    if name in ("escape", "ctrl-c", "typeahead"):
        unchanged(root, run)
    else:
        success(root, run)
    require(len(selections(root)) == 1, "duplicate selection")


def life(root, run, c, name):
    if name in ("dirty-target", "stale-buffer"):
        command(run, "e " + TARGET)
        wait(run, lambda s: "blue.txt" in s[-2])
        if name == "dirty-target":
            send(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        command(run, "bp")
        wait(run, lambda s: "ink.txt" in s[-2])
    if name in ("dirty-current", "dirty-source", "undo"):
        send(run, "iDraft<Esc>")
        wait(run, lambda s: "[+]" in s[-2])
    if name == "reload":
        command(run, "plugin-reload project_search")
        wait(run, lambda s: "Loaded project_search" in s[-1])
    if name in ("empty", "miss", "invalid", "clear", "no-match-later"):
        command(run, "ProjectSearch")
        capture(run, "")
        q = {"empty": "", "miss": "miss980", "invalid": "[", "clear": WORD, "no-match-later": WORD}[
            name
        ]
        if q:
            send(run, q)
            capture(run, q)
        if name in ("clear", "no-match-later"):
            other = "" if name == "clear" else "missing282"
            replace(run, q, other)
            capture(run, other)
        keys(run, ["Enter"])
        time.sleep(0.16)
        require(visible(rows(run)), "empty Enter moved")
        keys(run, ["Escape"])
        unchanged(root, run)
        return
    before = (root / c["path"]).read_bytes()
    if name == "stale-buffer":
        (root / TARGET).write_bytes(before + b"new\n")
    try:
        choose(run, c)
        if name == "bad-state":
            (root / ".state").write_text("unexpected")
        if name == "state-alias":
            (root / ".state").symlink_to(root / TARGET)
        keys(run, ["Enter"])
        if name == "search-only":
            time.sleep(0.18)
            require(visible(rows(run)) and not selections(root), "read-only opened")
            keys(run, ["Escape"])
            unchanged(root, run)
            return
        if name in ("bad-state", "state-alias"):
            s = returned(run)
            require("ink.txt" in s[-2] and "orchid39" not in s[0], "open after history failure")
            require((root / TARGET).read_bytes() == before, "modified target")
            return
        if name == "dirty-current":
            s = returned(run)
            require("ink.txt" in s[-2] and "[+]" in s[-2] and "Draft" in s[0], "dirty editor lost")
            require(not history(root, True), "stored rejected choice")
            return
        if name in ("dirty-target", "stale-buffer"):
            unchanged(root, run)
            command(run, "bn")
            s = wait(run, lambda s: "blue.txt" in s[-2])
            require(("Draft" in s[0]) == (name == "dirty-target"), "incorrect target state")
            return
        if name == "busy-retry":
            success(root, run)
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2])
            choose(run, c)
            keys(run, ["Enter"])
        success(root, run, persist=name != "nonpersistent")
        if name in ("dirty-source", "undo", "switch"):
            command(run, "bp")
            s = wait(run, lambda s: "ink.txt" in s[-2])
            if name != "switch":
                require("Draft" in s[0] and "[+]" in s[-2], "lost dirty source")
                if name == "undo":
                    send(run, "u")
                    wait(run, lambda s: "Draft" not in s[0] and "[+]" not in s[-2])
        if name == "repeated":
            choose(run, c)
            keys(run, ["Enter"])
            success(root, run)
        if name == "file-state":
            require((root / ".state").stat().st_mode & 0o077 == 0, "public state mode")
        if name == "nonpersistent":
            require(not (root / ".state").exists(), "implicit save")
    finally:
        if name == "stale-buffer":
            (root / TARGET).write_bytes(before)


def check(exe, vm, name):
    c = journey(name)
    if name == "dirty-current":
        c["path"] = SOURCE
        c["files"][SOURCE] = "first\n    orchid39\n"
        del c["files"][TARGET]
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:

        def setup(root, script, args):
            mode = (
                "hold-" + name
                if name in EARLY
                else "hold-select" if name in HOLD + DELAYED else name
            )
            intercept(root, args, vm, mode)
            if name == "private":
                state = root / ".state"
                state.write_text('{"red_plugin_state":1,"owners":{}}')
                state.chmod(0o600)

        try:
            with opened(
                exe,
                c,
                vm,
                navigate=name != "search-only",
                persist=name != "nonpersistent",
                modify=setup,
            ) as (root, run):
                if name in LIFE:
                    life(root, run, c, name)
                else:
                    relay_case(root, run, c, name, Path(tmp))
        except Exception as exc:
            raise RuntimeError(f"{name}: {exc}") from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    require(len(set(ALL)) == len(ALL), "duplicate case")
    results = {}
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(
                pool.map(lambda name: check(host.program(m), host.worker(m), name), ALL)
            )
        print(m, len(results[m]), "live project navigation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
