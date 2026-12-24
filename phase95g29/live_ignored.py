"""Intercept the real worker in disposable projects to probe filter lifetime and failure paths."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_ignored import WORK, host, verify, require, fixed
from reference_ignored import (
    case,
    opened,
    filters,
    saved,
    command,
    wait,
    key,
    rows,
    visible,
    status,
    history,
    frame,
    capture,
    picker_history,
    prompt,
    badges,
    DOT,
    IGNORE,
    RESET,
    TOGGLE,
    PLACEHOLDER,
    GRANT,
    OLD,
    NEW,
)
from channel_ignored import IGNORE as IGNORE_BINDING, RESET as RESET_BINDING
from live_open import returned, selections
from live_recall import raw, calls

INITIAL = [
    "initial-" + f
    for f in "injected ignored type missing alias duplicate no-reset no-ignore".split()
]
INITIAL += [
    "initial-" + k + "-" + f
    for k in ("ignore", "reset")
    for f in ("key", "label", "action", "extra")
]
BAD = [
    "bad-" + f
    for f in "id call handle seq request_id method unknown nested effect crash regex preview ignored hidden action no-action missing float type zero status query orphan".split()
]
TIMER = ["timer-" + f for f in "missing injected type forged".split()]
PENDING = ["pending-" + f for f in ("first", "query", "result", "timer")]
HOLD = (
    "escape ctrl-c timeout state-conflict reverse third reset mixed edit resize typeahead".split()
)
CONTROL = "raw extended reset-raw reset-extended reset-plain empty default immediate debounce mixed-rapid burst masked ignored-only preview history reload session retained split hint small dirty".split()
ALL = INITIAL + BAD + TIMER + PENDING + HOLD + CONTROL


def relay(root, args, vm, scenario):
    script = root / ".relay"
    script.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_ignored.py").read_text()
    )
    script.chmod(0o700)
    (root / ".control").write_text(
        json.dumps(dict(worker=str(vm), name=scenario, ignore=IGNORE_BINDING, reset=RESET_BINDING))
    )
    args[1] = str(script)


def expect(run, ignored, regex=True, q=DOT, count=None):
    if count is None:
        count = (4 if regex else 2) if ignored else 0
    label = f"{count} matches" if q else "Type to search"
    flags = ([] if regex else ["literal"]) + (["+ignored"] if ignored else [])
    return wait(
        run,
        lambda s: visible(s)
        and prompt(s, True) == (q or PLACEHOLDER)
        and status(s) == label
        and badges(s) == flags,
    )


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
    c = case(
        name,
        both=name in ("split", "hint", "small"),
        entries=[DOT] if name == "history" else [],
        initial_ignored=name in ("masked", "pending-first"),
    )
    # The relay contains serialized queries, do not let it become a match.
    c["files"][".ignore"] += ".trace\n.control\n.relay\n.waiting\n.release\n.ignore\n"
    grant = name not in ("masked", "initial-injected", "timer-injected")
    toggle = name != "ignored-only"
    persistent = name != "session"

    def setup(root, script, args):
        step = "hold-" + name[8:] if name in PENDING else "hold-filter" if name in HOLD else name
        relay(root, args, vm, step)

    with opened(
        exe,
        c,
        vm,
        grant=grant,
        visibility=False,
        toggle=toggle,
        navigate=name != "preview",
        persist=persistent,
        modify=setup,
    ) as (root, run):
        state = root / ".state"
        original = state.read_bytes() if persistent else None
        if name == "dirty":
            key(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        if name in INITIAL:
            command(run, "ProjectSearch")
            wait(run, lambda s: any(k in s[-1].lower() for k in ("failed", "invalid", "denied")))
            intact(root, run, original)
            return
        begin(run)
        if name in ("masked", "ignored-only", "hint"):
            help = str(rows(run)).lower()
            require(
                ("alt-i" in help) == grant
                and ("f6" in help) == grant
                and ("alt-r" in help) == toggle,
                "wrong grants in help",
            )
            if name == "hint":
                require(
                    all(
                        s in help for s in ("ctrl-h", "ctrl-l", "ctrl-s", "ctrl-v", "enter", "esc")
                    ),
                    "lost hints",
                )
        if name == "small":
            run("resize-window", "-t", "pilot", "-x", "58", "-y", "12")
            wait(run, lambda s: len(s) == 12 and visible(s))
        if name in ("empty", "default"):
            if name == "empty":
                key(run, IGNORE)
                expect(run, True, q="")
                require(saved(root, vm) == filters(True, False, True), "empty lost ignored")
            key(run, RESET)
            wait(run, lambda s: saved(root, vm) == filters() and not badges(s))
            require(
                not any(e["kind"] in ("timer", "first", "result") for _, e in calls(root)),
                "empty scan",
            )
            close(run)
            return
        key(run, DOT)
        if name in TIMER:
            intact(root, run, original)
            require("failed" in rows(run)[-1].lower(), "forged timer accepted")
            return
        if name in PENDING:
            wait(run, lambda s: (root / ".waiting").exists())
            raw(run, b"\x1bi\r")
            time.sleep(0.12)
            (root / ".release").touch()
        elif name == "debounce":
            key(run, IGNORE)
        else:
            expect(run, False)
            if name == "masked":
                raw(run, b"\x1b[105;3u\x1b[17~")
                time.sleep(0.18)
                expect(run, False)
                close(run)
                intact(root, run, original)
                require(
                    not any(e["kind"] == "filter" for _, e in calls(root)), "ignored grant leaked"
                )
                return
            if name == "burst":
                raw(run, b"\x1bi" * 5)
            elif name == "mixed-rapid":
                raw(run, b"\x1br\x1bi\x1b[17~\x1bi")
            elif name == "extended":
                raw(run, b"\x1b[105;3u")
            elif name == "raw":
                raw(run, b"\x1bi")
            else:
                key(run, IGNORE)
        if name in BAD:
            intact(root, run, original)
            require("failed" in rows(run)[-1].lower(), "accepted forged filter")
            return
        if name in HOLD:
            wait(run, lambda s: (root / ".waiting").exists())
            require(
                state.read_bytes() == original and "+ignored" not in str(rows(run)), "early commit"
            )
            if name == "timeout":
                intact(root, run, original)
                return
            if name == "state-conflict":
                original = b"external"
                state.write_bytes(original)
            if name in ("escape", "ctrl-c"):
                key(run, "Escape" if name == "escape" else "C-c")
            if name == "reverse":
                key(run, IGNORE)
            if name == "third":
                raw(run, b"\x1bi\x1bi")
            if name == "reset":
                key(run, RESET)
            if name == "mixed":
                raw(run, b"\x1br\x1b[17~\x1br\x1bi")
            if name == "edit":
                key(run, "x")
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
                    require(rows(run)[-1].strip(), "silent conflict")
                return
        ignored = name not in ("reset", "reverse", "pending-first")
        regex = name != "mixed"
        expect(
            run, ignored, regex, DOT + "x" if name == "edit" else DOT, 0 if name == "edit" else None
        )
        require(not selections(root), "stale Enter")
        require(
            not history(root, vm) and picker_history(root, vm) == c["entries"],
            "persisted pending query",
        )
        if persistent:
            owner = json.loads(state.read_bytes())["owners"]["project_search"]
            require(
                saved(root, vm) == filters(regex, False, ignored)
                and owner.get("project_ignored_command") == GRANT,
                "wrong preference",
            )
        else:
            require(not state.exists(), "persistent state created")
        if name == "immediate":
            events = [e["kind"] for _, e in calls(root)]
            require(
                "timer" not in events[events.index("filter") :]
                and "result" in events[events.index("filter") :],
                "delayed filter",
            )
        if name.startswith("reset-"):
            key(run, TOGGLE)
            expect(run, True, False)
            raw(
                run,
                {
                    "reset-raw": b"\x1b[17~",
                    "reset-extended": b"\x1b[57369;1u",
                    "reset-plain": b"\x1b[57369u",
                }[name],
            )
            expect(run, False)
            require(saved(root, vm) == filters(), "reset lost")
        if name == "preview":
            raw(run, b"\r\x13\x16")
            time.sleep(0.16)
            expect(run, True)
            require(not selections(root), "ignored granted navigation")
        if name == "ignored-only":
            raw(run, b"\x1b[114;3u")
            time.sleep(0.15)
            expect(run, True)
            key(run, RESET)
            expect(run, False)
        if name == "history":
            key(run, "x")
            expect(run, True, q=DOT + "x", count=0)
            key(run, OLD)
            expect(run, True)
            key(run, NEW)
            expect(run, True, q=DOT + "x", count=0)
        if name == "split":
            key(run, "C-v")
            require(
                frame(run, c, 2)["position"] == "2:3" and history(root, vm) == [DOT],
                "wrong ignored split",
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
            expect(run, True, q="")
            key(run, DOT)
            expect(run, True)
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
        print(m, len(results[m]), "ignore and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
