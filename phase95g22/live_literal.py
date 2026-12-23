"""Probe grants, stale callbacks, filter writes and target ownership in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_literal import WORK, ROOT, host, verify, require, fixed
from reference_literal import (
    example,
    opened,
    filters,
    saved,
    command,
    wait,
    press,
    rows,
    visible,
    status,
    history,
    frame,
    capture,
    picker_history,
    prompt,
    key,
    badge,
    DOT,
    TOGGLE,
    PLACEHOLDER,
    OLD,
    NEW,
    DEL,
    TARGET,
)
from channel_literal import BINDING
from live_open import change, returned, STALE, EARLY, selections
from live_recall import raw, calls

INITIAL = [
    "initial-" + k
    for k in "injected removed mode extra alias no-mode key label unknown duplicate".split()
]
BAD = [
    "bad-" + k
    for k in "id call seq handle request_id unknown effect nested method crash regex missing float status preview query type zero orphan".split()
]
PENDING = ["pending-" + s for s in EARLY]
HOLD = "escape ctrl-c replace reverse third timeout resize typeahead state-conflict".split()
CONTROL = "raw extended empty immediate debounce restore burst retained preview old old-preview small hint reload literal-timer timer-mode dirty session before-split repeat-history".split()
ALL = INITIAL + BAD + PENDING + HOLD + CONTROL + STALE


def relay(root, args, vm, scenario):
    script = root / ".relay"
    script.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_literal.py").read_text()
    )
    script.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(worker=str(vm), name=scenario, binding=BINDING)))
    args[1] = str(script)


def expect(run, q, label, literal):
    return wait(
        run,
        lambda s: visible(s)
        and prompt(s, True) == (q or PLACEHOLDER)
        and status(s) == label
        and badge(s) == literal,
    )


def view(run, literal):
    return expect(run, DOT, "2 matches" if literal else "4 matches", literal)


def intact(root, run, previous, dirty=False):
    returned(run)
    time.sleep(0.10)
    s = rows(run)
    require(
        "ink.txt" in s[-2]
        and "/2]" not in s[-2]
        and ("[+]" in s[-2]) == dirty
        and "FORGED" not in str(s),
        "document or focus changed",
    )
    if previous is not None:
        require((root / ".state").read_bytes() == previous, "changed preferences")


def begin(run):
    command(run, "ProjectSearch")
    capture(run, "")


def close(run):
    key(run, "Escape")
    returned(run)


def exercise(exe, vm, name):
    c = example(
        name,
        both=name in ("before-split", "hint", "small"),
        initial=False if name in ("old", "old-preview", "restore") else None,
        entries=["prior", DOT] if name == "repeat-history" else [],
    )
    if name == "other-line":
        c["files"][TARGET] += "end\n"
    grant = name not in ("initial-injected", "old", "old-preview")
    navigate = name not in ("preview", "old-preview")
    persistent = name != "session"

    def setup(root, script, args):
        step = "hold-" + name[8:] if name in PENDING else "hold-toggle" if name in HOLD else name
        relay(root, args, vm, step)

    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        with opened(
            exe, c, vm, grant=grant, navigate=navigate, persist=persistent, modify=setup
        ) as (root, run):
            state = root / ".state"
            original = state.read_bytes() if persistent else None
            if name == "dirty":
                press(run, "iDraft<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
            if name in INITIAL:
                command(run, "ProjectSearch")
                wait(
                    run, lambda s: any(k in s[-1].lower() for k in ("failed", "invalid", "denied"))
                )
                intact(root, run, original)
                return
            begin(run)
            if name in ("old", "old-preview"):
                require(
                    not badge(rows(run)) and "alt-r" not in str(rows(run)).lower(), "grant leaked"
                )
                press(run, DOT)
                view(run, False)
                raw(run, b"\x1b[114;3u")
                time.sleep(0.15)
                view(run, False)
                close(run)
                intact(root, run, original)
                return
            if name == "hint":
                s = str(rows(run)).lower()
                require(
                    all(
                        k in s
                        for k in ("alt-r", "ctrl-h", "ctrl-l", "ctrl-s", "ctrl-v", "enter", "esc")
                    ),
                    "lost help",
                )
            if name == "small":
                run("resize-window", "-t", "pilot", "-x", "48", "-y", "10")
                wait(run, lambda s: len(s) == 10 and visible(s))
            if name == "restore":
                require(badge(rows(run)), "missing restored badge")
                press(run, DOT)
                view(run, True)
                key(run, TOGGLE)
                view(run, False)
                close(run)
                require(saved(root, vm) == filters(True), "restore not reversed")
                return
            if name in ("empty", "literal-timer", "timer-mode"):
                key(run, TOGGLE)
                expect(run, "", "Type to search", True)
                after = state.read_bytes()
                if name == "empty":
                    require(saved(root, vm) == filters(False), "mode not saved")
                    require(
                        not any(e["kind"] in ("timer", "first", "result") for _, e in calls(root)),
                        "empty scan",
                    )
                    close(run)
                    intact(root, run, after)
                    return
                press(run, DOT)
                if name == "timer-mode":
                    intact(root, run, after)
                    require("failed" in rows(run)[-1].lower(), "wrong mode accepted")
                    return
                view(run, True)
                close(run)
                intact(root, run, after)
                return
            if name == "repeat-history":
                press(run, "draft")
                expect(run, "draft", "0 matches", False)
                press(run, OLD)
                view(run, False)
                key(run, TOGGLE)
                view(run, True)
                press(run, OLD)
                expect(run, "prior", "0 matches", True)
                press(run, NEW)
                view(run, True)
                press(run, NEW)
                expect(run, "draft", "0 matches", True)
                close(run)
                require(picker_history(root, vm) == ["prior", DOT], "draft modified history")
                return
            press(run, DOT)
            if name in PENDING:
                wait(run, lambda s: (root / ".waiting").exists())
                raw(run, b"\x1br\r")
                time.sleep(0.12)
                (root / ".release").touch()
            elif name == "debounce":
                key(run, TOGGLE)
            else:
                view(run, False)
                if name == "burst":
                    raw(run, b"\x1br" * 5)
                elif name == "extended":
                    raw(run, b"\x1b[114;3u")
                elif name == "raw":
                    raw(run, b"\x1br")
                else:
                    key(run, TOGGLE)
            if name in BAD:
                intact(root, run, original)
                require("failed" in rows(run)[-1].lower(), "accepted forged mode")
                return
            if name in HOLD:
                wait(run, lambda s: (root / ".waiting").exists())
                if name == "timeout":
                    intact(root, run, original)
                    return
                if name == "state-conflict":
                    state.write_bytes(b"external")
                    original = b"external"
                if name in ("escape", "ctrl-c"):
                    press(run, "Escape" if name == "escape" else "C-c")
                if name == "reverse":
                    key(run, TOGGLE)
                if name == "third":
                    raw(run, b"\x1br\x1br")
                if name == "replace":
                    press(run, "x")
                if name == "typeahead":
                    raw(run, b"\r\x13\x16")
                if name == "resize":
                    run("resize-window", "-t", "pilot", "-x", "90", "-y", "31")
                    wait(run, lambda s: len(s) == 31 and visible(s))
                time.sleep(0.14)
                (root / ".release").touch()
                if name in ("escape", "ctrl-c", "state-conflict"):
                    intact(root, run, original)
                    if name == "state-conflict":
                        require(rows(run)[-1].strip(), "silent save failure")
                    return
                if name == "reverse":
                    view(run, False)
                    close(run)
                    require(saved(root, vm) in (None, filters(True)), "stale literal persisted")
                    return
                if name == "replace":
                    expect(run, DOT + "x", "0 matches", True)
                    close(run)
                    require(saved(root, vm) == filters(False), "lost preference")
                    return
            screen = view(run, True)
            require(not selections(root), "stale Enter")
            require(
                not history(root, vm) and not picker_history(root, vm), "toggle remembered query"
            )
            if persistent:
                require(saved(root, vm) == filters(False), "literal not saved")
            else:
                require(not state.exists(), "persistent state created")
            if name == "immediate":
                stream = [e for _, e in calls(root)]
                i = next(i for i, e in enumerate(stream) if e["kind"] == "toggle")
                require(
                    [e["kind"] for e in stream[i:]] == ["toggle", "first", "result"],
                    "extra debounce",
                )
            if name in STALE:
                after = state.read_bytes()
                with change(root, Path(folder), name):
                    press(run, "Enter")
                    intact(root, run, None if name == "private" else after)
                    if name == "private":
                        require((root / TARGET).read_bytes() == after, "private state changed")
                    require("Cannot open result" in rows(run)[-1], "opened changed file")
                if name == "ignore":
                    (root / ".ignore").write_text(c["files"][".ignore"])
                return
            if name == "preview":
                raw(run, b"\r\x13\x16")
                time.sleep(0.14)
                view(run, True)
                require(not selections(root), "preview granted open")
            if name == "before-split":
                press(run, "C-v")
                require(frame(run, c, 2)["position"] == "2:3", "wrong split")
                require(
                    history(root, vm) == [DOT] and saved(root, vm) == filters(False),
                    "split lost mode",
                )
                return
            close(run)
            if name == "dirty":
                require("[+]" in rows(run)[-2], "lost edit")
            if name in ("reload", "session", "retained"):
                if name == "reload":
                    command(run, "plugin-reload project_search")
                    wait(run, lambda s: "Loaded project_search" in s[-1])
                begin(run)
                require(badge(rows(run)), "forgot mode")
                press(run, DOT)
                view(run, True)
                close(run)
                if not persistent:
                    require(not state.exists(), "session wrote state")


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
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "toggle and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
