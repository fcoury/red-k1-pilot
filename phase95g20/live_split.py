"""Exercise stale selections, action substitution, direction and rollback in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_split import WORK, host, verify, fixed, require
from reference_split import (
    CHORD,
    opened,
    command,
    wait,
    visible,
    choose,
    send,
    keys,
    status,
    rows,
    focus,
    history,
    capture,
)
from cases_split import split, WORD, TARGET, SOURCE
from channel_split import BINDINGS
from live_open import (
    intercept,
    selections,
    unchanged,
    change,
    returned,
    BAD,
    STALE,
    DELAYED,
    HOLD,
    EARLY,
)

DESCRIPTORS = [
    "bindings-" + x
    for x in (
        "injected",
        "reversed",
        "missing",
        "empty",
        "duplicate",
        "key",
        "label",
        "name",
        "extra",
        "third",
    )
]
ACTIONS = ["to-current", "to-horizontal", "to-vertical", "to-unknown"]
CHECKS = [
    "search-only",
    "open-only",
    "enter",
    "empty",
    "miss",
    "invalid",
    "reload",
    "undo",
    "hint",
    "nonpersistent",
    "dirty-target",
    "dirty-shared",
    "history-error",
    "existing",
    "existing-dirty",
    "already-vertical",
    "small",
    "shrink",
    "cancel-small",
    "cancel-after-restore",
    "second",
    "dense",
]
ALL = BAD + STALE + DELAYED + HOLD + EARLY + DESCRIPTORS + ACTIONS + CHECKS


def relay(root, args, vm, name):
    script = root / ".relay"
    script.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_split.py").read_text()
    )
    script.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(worker=str(vm), name=name, bindings=BINDINGS)))
    args[1] = str(script)


def press(run, key):
    run("send-keys", "-t", "pilot", key)


def success(root, run, axis, pos="2:4", persist=True):
    s = wait(
        run, lambda s: not visible(s) and "blue.txt" in s[-2] and s[-2].endswith(f" {pos} [2/2]")
    )
    require(
        ("│" in s[0]) == (axis == "vertical")
        and any(r.startswith("───") for r in s) == (axis == "horizontal"),
        "wrong direction",
    )
    require(history(root, True) == ([WORD] if persist else []), "wrong history")
    require("[+]" not in s[-2], "unexpected edit")
    accepted = selections(root)
    require(len(accepted) == 1 and accepted[0]["action"] == "open_" + axis, "wrong action")


def resize(run, w, h):
    run("resize-window", "-t", "pilot", "-x", str(w), "-y", str(h))
    wait(
        run,
        lambda s: len(s) == h
        and ("Resize to" in str(s) if w < 48 or h < 10 else "NORMAL" in s[-2]),
    )


def exercise(root, run, c, name, outer):
    axis = c["axis"]
    key = CHORD[axis]
    if name in DESCRIPTORS:
        command(run, "ProjectSearch")
        wait(
            run,
            lambda s: "failed" in s[-1].lower()
            or "invalid" in s[-1].lower()
            or "denied" in s[-1].lower(),
        )
        unchanged(root, run)
        return
    if name in ("empty", "miss", "invalid") or name in EARLY:
        command(run, "ProjectSearch")
        capture(run, "")
        if name in EARLY:
            send(run, WORD)
            wait(run, lambda s: (root / ".waiting").exists())
            press(run, key)
            time.sleep(0.09)
            (root / ".release").touch()
            capture(run, WORD)
            require(not selections(root), "accepted before final row")
            press(run, key)
            success(root, run, axis)
            return
        if name != "empty":
            q = "[" if name == "invalid" else "zero787"
            send(run, q)
            capture(run, q)
        press(run, key)
        time.sleep(0.1)
        require(visible(rows(run)) and not selections(root), "empty action")
        keys(run, ["Escape"])
        unchanged(root, run)
        return
    if name == "dense":
        command(run, "ProjectSearch")
        capture(run, "")
        send(run, WORD)
        wait(run, lambda s: status(s).startswith("500 matches"))
        press(run, key)
        success(root, run, axis, pos="1:1")
        return
    if name in ("existing", "existing-dirty", "already-vertical"):
        command(run, "vsplit" if name == "already-vertical" else "split")
        wait(run, lambda s: "[2/2]" in s[-2])
        send(run, "j2l")
        wait(run, lambda s: "2:3 [2/2]" in s[-2])
    if name == "reload":
        command(run, "plugin-reload project_search")
        wait(run, lambda s: "Loaded project_search" in s[-1])
    if name == "dirty-target":
        command(run, "e " + TARGET)
        wait(run, lambda s: "blue.txt" in s[-2])
    if name in ("dirty-target", "dirty-shared", "undo", "existing-dirty"):
        send(run, "iDraft<Esc>")
        wait(run, lambda s: "[+]" in s[-2])
        if name == "dirty-target":
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2])
    before = rows(run)
    choose(run, c)
    if name in ("search-only", "open-only"):
        for chord in ("C-s", "C-v"):
            press(run, chord)
            time.sleep(0.1)
            require(visible(rows(run)) and not selections(root), "permission widened")
        keys(run, ["Escape"])
        unchanged(root, run)
        return
    if name == "hint":
        text = str(rows(run))
        require("Ctrl-s" in text and "Ctrl-v" in text and "Enter" in text, "missing shortcut hints")
    if name == "small":
        resize(run, 48, 10)
        wait(run, lambda s: any("blue.txt" in r for r in s))
    if name in ("dirty-target", "dirty-shared", "existing", "existing-dirty", "already-vertical"):
        press(run, key)
        message = (
            "Already split"
            if name in ("existing", "existing-dirty", "already-vertical")
            else "unsaved"
        )
        wait(run, lambda s: message in s[-1])
        require(
            rows(run)[:-1] == before[:-1] and not history(root, True),
            "view or history changed on refusal",
        )
        if message == "Already split":
            command(run, "close")
            wait(run, lambda s: "[1/2]" not in s[-2] and "[2/2]" not in s[-2])
            command(run, "bn")
            time.sleep(0.16)
            require("ink.txt" in rows(run)[-2], "published third file")
        return
    if name in STALE:
        with change(root, outer, name):
            press(run, key)
            unchanged(root, run)
            require("Cannot open result" in rows(run)[-1], "no stale notice")
        return
    if name == "history-error":
        state = root / ".state"
        state.write_bytes(b"external")
        press(run, key)
        s = returned(run)
        require(
            "ink.txt" in s[-2] and "/2]" not in s[-2] and state.read_bytes() == b"external",
            "history conflict",
        )
        return
    if name == "enter":
        press(run, "Enter")
        s = wait(run, lambda s: not visible(s) and "blue.txt" in s[-2] and s[-2].endswith(" 2:4"))
        require("action" not in selections(root)[0] and "/2]" not in s[-2], "changed Enter")
        return
    press(run, key)
    if name in BAD + ACTIONS:
        unchanged(root, run)
        require(
            "failed" in rows(run)[-1].lower() and "/2]" not in rows(run)[-2],
            "accepted forged direction",
        )
        return
    if name in DELAYED + HOLD + ["shrink", "cancel-small", "cancel-after-restore"]:
        wait(run, lambda s: (root / ".waiting").exists())
        if name in DELAYED:
            with change(root, outer, name[5:]):
                (root / ".release").touch()
                unchanged(root, run)
            return
        if name == "timeout":
            unchanged(root, run)
            return
        if name in ("escape", "ctrl-c"):
            press(run, "Escape" if name == "escape" else "C-c")
        if name == "typeahead":
            send(run, "iFORGED<Esc>")
        if name == "duplicate":
            press(run, "C-v" if axis == "horizontal" else "C-s")
            keys(run, ["Enter", "Down"])
        if name == "resize":
            resize(run, 97, 31)
        if name in ("shrink", "cancel-small", "cancel-after-restore"):
            resize(run, 36, 8)
            if name == "cancel-small":
                keys(run, ["Escape"])
            if name == "cancel-after-restore":
                resize(run, 80, 24)
        time.sleep(0.12)
        (root / ".release").touch()
        if name in ("shrink", "cancel-small"):
            time.sleep(0.2)
            resize(run, 80, 24)
        if name in (
            "escape",
            "ctrl-c",
            "typeahead",
            "shrink",
            "cancel-small",
            "cancel-after-restore",
        ):
            unchanged(root, run)
            return
    success(
        root, run, axis, pos="3:3" if name == "second" else "2:4", persist=name != "nonpersistent"
    )
    if name == "undo":
        focus(run)
        s = wait(run, lambda s: "[1/2]" in s[-2])
        require("[+]" in s[-2] and "Draft" in s[0], "lost dirty source")
        send(run, "u")
        wait(run, lambda s: "[+]" not in s[-2] and "Draft" not in s[0])


def check(exe, vm, name):
    vertical = name == "to-horizontal" or (
        name not in ("to-vertical", "direction") and ALL.index(name) % 2 == 1
    )
    c = split(
        name,
        "vertical" if vertical else "horizontal",
        path=SOURCE if name == "dirty-shared" else TARGET,
    )
    if name == "second":
        c["files"][TARGET] = "start\n   orchid39\n  orchid39\n"
        c["down"] = 1
    if name == "dense":
        c["files"][TARGET] = ((WORD + " ") * 48 + "\n") * 500

    def setup(root, script, args):
        if name in DESCRIPTORS + ACTIONS:
            relay(root, args, vm, name)
        else:
            mode = (
                "hold-" + name
                if name in EARLY
                else (
                    "hold-select"
                    if name in HOLD + DELAYED + ["shrink", "cancel-small", "cancel-after-restore"]
                    else name
                )
            )
            intercept(root, args, vm, mode)
        if name == "private":
            state = root / ".state"
            state.write_text('{"red_plugin_state":1,"owners":{}}')
            state.chmod(0o600)

    try:
        with tempfile.TemporaryDirectory(dir=WORK) as outer:
            with opened(
                exe,
                c,
                vm,
                grant=name not in ("open-only", "search-only", "bindings-injected"),
                navigate=name != "search-only",
                persist=name != "nonpersistent",
                modify=setup,
            ) as (root, run):
                exercise(root, run, c, name, Path(outer))
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    require(len(set(ALL)) == len(ALL), "duplicate test")
    results = {}
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "split action and lifecycle checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
