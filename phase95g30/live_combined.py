"""Exercise the editor and real worker with delayed and malformed filter replies."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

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
    PLACEHOLDER,
)
from live_ignored import (
    BAD,
    INITIAL,
    TIMER,
    PENDING,
    relay,
    begin,
    close,
    intact,
    raw,
    calls,
    selections,
)
from review_ignored import flag_words

# Hold the first Ctrl-E while more keys arrive. Visibility changes do not
# commute. Track the expected states from the original guest's truth table.
E = b"\x05"
H = b"\x1bh"
I = b"\x1bi"
R = b"\x1br"
F = b"\x1b[17~"
BURSTS = {
    "double": E,
    "third": E + E,
    "hidden-first": H + E,
    "hidden-last": E + H,
    "ignore-first": I + E,
    "ignore-last": E + I,
    "reset": F,
    "after-reset": F + E,
    "literal": R + E,
    "mixed": I + H + E + I + E,
    "restore": E + F + H + E + I + E,
    "rapid": (H + E + I + E) * 4,
    "repeat-after-reset": R + F + E + R + E,
}
HOLD = "escape ctrl-c timeout state-conflict edit resize typeahead".split() + list(BURSTS)
CONTROL = "raw extended empty debounce immediate preview split history session reload dirty literal-first combined-only".split()
GRANTS = ["grants-" + h + i + r for h in "01" for i in "01" for r in "01"]
ALL = INITIAL + BAD + TIMER + PENDING + HOLD + CONTROL + GRANTS


def apply(keys, h=False, i=False, r=True):
    while keys:
        if keys.startswith(E):
            h = i = not h
            keys = keys[1:]
        elif keys.startswith(H):
            h = not h
            keys = keys[2:]
        elif keys.startswith(I):
            i = not i
            keys = keys[2:]
        elif keys.startswith(R):
            r = not r
            keys = keys[2:]
        elif keys.startswith(F):
            h = i = False
            r = True
            keys = keys[len(F) :]
        else:
            raise ValueError(keys)
    return h, i, r


def expect(run, h, i, r=True, q=DOT):
    count = (4 if r else 2) if h and i and q == DOT else 0
    label = f"{count} matches" if q else "Type to search"
    return wait(
        run,
        lambda s: visible(s)
        and prompt(s, True) == (q or PLACEHOLDER)
        and status(s) == label
        and badges(s) == flag_words(h, i, r),
    )


def confirm(root, vm, h, i, r):
    owner = json.loads((root / ".state").read_bytes())["owners"]["project_search"]
    require(
        saved(root, vm) == filters(r, h, i)
        and owner.get("project_ignored_command") == GRANT
        and owner.get("project_hidden_command") == GRANT,
        "lost combined preference",
    )


def exercise(exe, vm, name):
    # Keep the trace outside the workspace, even with both filters on.
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        return trial(exe, vm, name, Path(tmp))


def trial(exe, vm, name, peer):
    first = name == "pending-first"
    c = case(
        name,
        both=name == "split",
        initial_hidden=first,
        initial_ignored=first,
        entries=["^ Fooxbar"] if name == "history" else [],
    )
    h = True
    i = name not in ("initial-injected", "timer-injected")
    r = name != "combined-only"
    if name in GRANTS:
        h, i, r = [x == "1" for x in name[-3:]]
    persist = name != "session"

    def setup(root, script, args):
        scenario = (
            "hold-" + name[8:] if name in PENDING else "hold-filter" if name in HOLD else name
        )
        relay(peer, args, vm, scenario)

    with opened(
        exe,
        c,
        vm,
        grant=i,
        visibility=h,
        toggle=r,
        navigate=name not in ("preview", "combined-only"),
        persist=persist,
        modify=setup,
    ) as (root, run):
        state = root / ".state"
        original = state.read_bytes() if persist else None
        if name == "dirty":
            key(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        if name in INITIAL:
            command(run, "ProjectSearch")
            wait(run, lambda s: any(k in s[-1].lower() for k in ("invalid", "failed", "denied")))
            intact(root, run, original)
            return
        begin(run)
        if name in GRANTS or name == "combined-only":
            help = str(rows(run)).lower()
            for hint, allow in (("ctrl-e", h and i), ("alt-h", h), ("alt-i", i), ("alt-r", r)):
                require((hint in help) == allow, f"wrong {hint} hint")
        if name == "empty":
            key(run, COMBINE)
            expect(run, True, True, q="")
            confirm(root, vm, True, True, True)
            events = [e for _, e in calls(peer)]
            require(
                [e["action"] for e in events if e["kind"] == "filter"] == ["toggle_all"],
                "not one toggle",
            )
            require(
                not any(e["kind"] in ("timer", "first", "result") for e in events), "empty scan"
            )
            close(run)
            return
        key(run, DOT)
        if name in TIMER:
            intact(root, run, original)
            require("failed" in rows(run)[-1].lower(), "forged timer accepted")
            return
        if name in PENDING:
            wait(run, lambda s: (peer / ".waiting").exists())
            raw(run, E + b"\r")
            time.sleep(0.14)
            (peer / ".release").touch()
        elif name == "debounce":
            key(run, COMBINE)
        else:
            expect(run, False, False)
            if not (h and i):
                raw(run, E + b"\x1b[101;5u")
                time.sleep(0.18)
                expect(run, False, False)
                require(not any(e["kind"] == "filter" for _, e in calls(peer)), "grant leaked")
                close(run)
                intact(root, run, original)
                return
            if name == "literal-first":
                key(run, TOGGLE)
                expect(run, False, False, False)
            if name == "extended":
                raw(run, b"\x1b[101;5u")
            elif name == "raw":
                raw(run, E)
            else:
                key(run, COMBINE)
        if name in BAD:
            intact(root, run, original)
            require("failed" in rows(run)[-1].lower(), "forged combined filter accepted")
            return
        if name in HOLD:
            wait(run, lambda s: (peer / ".waiting").exists())
            require(
                state.read_bytes() == original and not badges(rows(run)),
                "partial visibility before confirmation",
            )
            if name == "timeout":
                intact(root, run, original)
                return
            if name == "state-conflict":
                original = b"external"
                state.write_bytes(original)
            if name in ("escape", "ctrl-c"):
                key(run, "Escape" if name == "escape" else "C-c")
            if name in BURSTS:
                raw(run, BURSTS[name])
            if name == "edit":
                key(run, "x")
            if name == "typeahead":
                raw(run, b"\r\x13\x16")
            if name == "resize":
                run("resize-window", "-t", "pilot", "-x", "90", "-y", "31")
                wait(run, lambda s: len(s) == 31 and visible(s))
            time.sleep(0.15)
            (peer / ".release").touch()
            if name in ("escape", "ctrl-c", "state-conflict"):
                intact(root, run, original)
                if name == "state-conflict":
                    require(rows(run)[-1].strip(), "silent conflict")
                return
        hidden, ignored, regex = apply(
            E + BURSTS.get(name, b""), first, first, name != "literal-first"
        )
        expect(run, hidden, ignored, regex, DOT + "x" if name == "edit" else DOT)
        if persist:
            wait(run, lambda s: saved(root, vm) == filters(regex, hidden, ignored))
            confirm(root, vm, hidden, ignored, regex)
        else:
            require(not state.exists(), "created state")
        require(not selections(peer), "stale selection")
        require(
            not history(root, vm) and picker_history(root, vm) == c["entries"], "unexpected history"
        )
        events = [e for _, e in calls(peer)]
        proposals = [e for e in events if e["kind"] == "filter"]
        seqs = [e["seq"] for e in proposals]
        require(seqs and seqs == sorted(set(seqs)), "bad continuation sequence")
        if name in ("immediate", "raw", "extended", "combined-only"):
            require(
                len(proposals) == 1
                and proposals[0]["action"] == "toggle_all"
                and proposals[0]["hidden"]
                and proposals[0]["ignored"],
                "split action",
            )
            following = [e["kind"] for e in events[events.index(proposals[0]) + 1 :]]
            require(
                "timer" not in following and following.count("result") == 1,
                "incorrect result sequence",
            )
        if name in ("preview", "combined-only"):
            raw(run, b"\r\x13\x16")
            time.sleep(0.16)
            expect(run, True, True)
            require(not selections(peer), "ungranted open")
        if name == "history":
            key(run, OLD)
            wait(run, lambda s: status(s) == "1 matches" and prompt(s, True) == "^ Fooxbar")
            key(run, NEW)
            expect(run, True, True)
        if name == "split":
            key(run, "C-v")
            require(
                frame(run, c, 2)["position"] == "2:3" and history(root, vm) == [DOT],
                "wrong split target",
            )
            return
        close(run)
        if name == "dirty":
            require("[+]" in rows(run)[-2], "lost edit")
        if name in ("session", "reload"):
            if name == "reload":
                command(run, "plugin-reload project_search")
                wait(run, lambda s: "Loaded project_search" in s[-1])
            begin(run)
            expect(run, True, True, q="")
            key(run, DOT)
            expect(run, True, True)
            close(run)
            if not persist:
                require(not state.exists(), "session became persistent")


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
        print(m, len(results[m]), "combined action and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
