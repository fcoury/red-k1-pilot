"""Exercise panel isolation, deferred input, invalid replies and lifecycle with real workers."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panel import WORK, host, fixed, verify, require
from reference_panel import (
    example,
    panel,
    begin,
    export,
    inspect,
    snapshot,
    command,
    wait,
    rows,
    key,
    visible,
    status,
    history,
    picker_history,
    saved,
    capture,
    badge,
    prompt,
    DOT,
    TITLE,
    EXPORT,
    F4,
    TOGGLE,
    TARGET,
)
from channel_panel import BINDING
from live_recall import raw, calls
from live_open import selections

INITIAL = ["initial-" + x for x in "missing injected null duplicate key action label extra".split()]
BAD = [
    "bad-" + x
    for x in "id call seq handle turn index request_id count width title side panel_id unknown nested method effect type float missing focus crash orphan stale".split()
]
CLOSE = ["close-" + x for x in "id effect nested".split()]
PENDING = ["pending-" + x for x in "query timer first result preview toggle".split()]
HOLD = [
    "delayed-" + x
    for x in "escape ctrl-c edit turn resize timeout paste down preview enter".split()
]
CONTROL = (
    """burst burst-c raw clear literal hidden dense row hint small reload unload again no-grant
dirty guarded focused insert paste mouse cancel edit right below enter no-open repeat twice
no-state filter discard narrow resize shrink no-reread close-held close-timeout""".split()
)
ALL = INITIAL + BAD + CLOSE + PENDING + HOLD + CONTROL


def relay(root, args, vm, scenario):
    script = root / ".relay"
    script.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_panel.py").read_text()
    )
    script.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(worker=str(vm), name=scenario, binding=BINDING)))
    args[1] = str(script)


def exports(root):
    return [e for _, e in calls(root) if e["kind"] == "panel"]


def closes(root):
    return [
        r
        for _, r in map(json.loads, (root / ".trace").read_text().splitlines())
        if r.get("op") == "project_panel_close"
    ]


def intact(root, run, dirty=False):
    wait(run, lambda s: not visible(s) and TITLE not in s[0])
    time.sleep(0.10)
    s = rows(run)
    require(
        "ink.txt" in s[-2]
        and "NORMAL" in s[-2]
        and ("[+]" in s[-2]) == dirty
        and "/2]" not in s[-2]
        and "FORGED" not in str(s)
        and TITLE not in s[0],
        "editor changed",
    )
    require(not selections(root), "escaped selection")


def close_panel(root, run):
    key(run, "q")
    wait(run, lambda s: TITLE not in s[0] and bool(closes(root)))
    end = closes(root)[-1]
    last = exports(root)[-1]
    require(all(last[k] == end[k] for k in ("handle", "turn")), "wrong panel closed")


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


def exercise(exe, vm, name):
    split = name in ("hint", "small", "right", "below")
    allow = name not in ("no-grant", "initial-injected")
    dirty = name in ("dirty", "no-grant", "guarded")
    c = example(
        name,
        count=500 if name == "dense" else 6,
        dirty=dirty,
        both=split,
        navigate=split or name in ("enter", "delayed-enter", "focused"),
        grant=name in ("pending-toggle", "literal", "hint", "small"),
    )
    if name == "filter":
        c["files"][".ignore"] += "ignored.txt\n"
        for path in (".hidden.txt", "ignored.txt"):
            c["files"][path] = "secret foo.bar\n"

    def setup(root, script, args):
        mode = (
            "hold-" + name[8:]
            if name in PENDING
            else (
                "hold-panel"
                if name in HOLD
                else "hold-close" if name in ("close-held", "close-timeout") else name
            )
        )
        relay(root, args, vm, mode)

    with panel(exe, c, vm, allow=allow, modify=setup, persist=name != "no-state") as (root, run):
        state = root / ".state"
        waiting = root / ".waiting"
        release = root / ".release"
        width = 80
        if name in INITIAL:
            command(run, "ProjectSearch")
            wait(run, lambda s: any(w in s[-1].lower() for w in ("invalid", "failed", "denied")))
            intact(root, run)
            require(not state.exists() and not exports(root), "injected grant")
            return
        if name in PENDING:
            command(run, "ProjectSearch")
            capture(run, "")
            if name == "pending-preview":
                key(run, DOT)
                capture(run, DOT)
                key(run, F4)
            else:
                key(run, TOGGLE if name == "pending-toggle" else DOT)
            wait(run, lambda s: waiting.exists())
            key(run, EXPORT)
            time.sleep(0.12)
            release.touch()
            if name == "pending-toggle":
                wait(run, lambda s: badge(s))
                key(run, DOT)
            capture(run, DOT)
            time.sleep(0.15)
            require(not exports(root) and TITLE not in rows(run)[0], "exported pending result")
        else:
            begin(run, c)
        if name == "no-grant":
            require("ctrl-q" not in str(rows(run)).lower(), "export advertised without grant")
            key(run, EXPORT)
            wait(run, lambda s: "Unwritten changes" in s[-1])
            if visible(rows(run)):
                key(run, "Escape")
            intact(root, run, True)
            require(not exports(root), "exported without permission")
            return
        if name == "cancel":
            key(run, "C-c")
            intact(root, run)
            require(not exports(root) and not closes(root), "published on cancellation")
            return
        if name in ("hint", "small"):
            if name == "small":
                key(run, "resize-48-10")
                time.sleep(0.15)
            hint = str(rows(run)).lower()
            require("ctrl-q" in hint or "c-q" in hint, "missing panel hint " + hint[-280:])
            if name == "hint":
                require(
                    all(
                        k in hint
                        for k in (
                            "alt-p",
                            "f4",
                            "alt-r",
                            "ctrl-h",
                            "ctrl-l",
                            "ctrl-s",
                            "ctrl-v",
                            "enter",
                            "esc",
                        )
                    ),
                    "lost shortcuts",
                )
            if name == "small":
                key(run, "resize-80-24")
        if name == "shrink":
            key(run, "resize-40-8")
            key(run, EXPORT)
            time.sleep(0.14)
            key(run, "resize-80-24")
            capture(run, DOT)
            require(not exports(root), "published on tiny screen")
        if name == "clear":
            raw(run, b"\x7f" * len(DOT))
            capture(run, "")
        if name == "literal":
            key(run, TOGGLE)
            wait(run, lambda s: badge(s) and status(s) == "6 matches")
        if name == "hidden":
            key(run, F4)
            wait(run, lambda s: any(e["kind"] == "preview" for _, e in calls(root)))
            time.sleep(0.1)
        if name == "no-open":
            raw(run, b"\r\x13\x16")
            time.sleep(0.1)
            capture(run, DOT)
        if name == "row":
            key(run, "Down")
        if name in BAD:
            if name == "bad-stale":
                export(run)
            key(run, EXPORT)
            intact(root, run)
            require(
                len(exports(root)) == (2 if name == "bad-stale" else 1) and not state.exists(),
                "invalid export effect",
            )
            return
        if name == "no-reread":
            (root / TARGET).rename(root / "moved")
        if name in HOLD:
            key(run, EXPORT)
            wait(run, lambda s: waiting.exists())
            if name == "delayed-timeout":
                intact(root, run)
                release.touch()
                require(not state.exists(), "timeout wrote preferences")
                return
            if name == "delayed-resize":
                width = 100
                key(run, "resize-100-28")
            else:
                raw(
                    run,
                    {
                        "delayed-escape": b"\x1b",
                        "delayed-ctrl-c": b"\x03",
                        "delayed-edit": b"x",
                        "delayed-turn": b"\x11",
                        "delayed-paste": b"\x1b[200~xy\x1b[201~",
                        "delayed-down": b"\x1b[B",
                        "delayed-preview": b"\x1bOS",
                        "delayed-enter": b"\x1b[B\r",
                    }[name],
                )
            time.sleep(0.12)
            require(
                visible(rows(run)) and TITLE not in rows(run)[0] and not selections(root),
                "premature publication",
            )
            release.touch()
            if name == "delayed-turn":
                wait(run, lambda s: len(exports(root)) == 2)
            if name == "delayed-down":
                time.sleep(0.12)
                key(run, EXPORT)
                wait(run, lambda s: len(exports(root)) == 2)
                require(exports(root)[1]["index"] == 2, "lost queued down")
            if name in ("delayed-edit", "delayed-paste"):
                capture(run, DOT + ("x" if name == "delayed-edit" else "xy"))
            if name == "delayed-preview":
                wait(run, lambda s: any(e["kind"] == "preview" for _, e in calls(root)))
        elif name in ("burst", "burst-c", "raw"):
            raw(run, {"burst": b"\x11\x1b", "burst-c": b"\x11\x03", "raw": b"\x11"}[name])
        else:
            export(run)
        wait(run, lambda s: TITLE in s[0])
        if name == "no-reread":
            (root / "moved").rename(root / TARGET)
        if name in ("enter", "right", "below", "delayed-enter"):
            if name != "delayed-enter":
                key(run, "Down")
                key(run, {"right": "C-v", "below": "C-s"}.get(name, "Enter"))
            wait(run, lambda s: not visible(s) and "blue.txt" in s[-2] and "2:5" in s[-2])
            require(
                len(selections(root)) == 1 and history(root, vm) == [DOT], "lost picker selection"
            )
            close_panel(root, run)
            return
        if name == "repeat":
            key(run, EXPORT)
            wait(run, lambda s: len(exports(root)) == 2)
            require([e["turn"] for e in exports(root)] == [1, 2], "turn order")
        if name == "edit":
            key(run, "x")
            capture(run, DOT + "x")
        if name not in ("burst", "burst-c", "delayed-escape", "delayed-ctrl-c"):
            key(run, "Escape")
        obs = snapshot(run, root, width, False)
        count = 0 if name == "clear" else 21 if name == "dense" else 6
        require(
            len(obs["rows"]) == count and obs["selected"] == (1 if count else None),
            "unexpected snapshot " + str(obs)[:156],
        )
        require(
            exports(root)[0]["index"] == (0 if not count else 2 if name == "row" else 1),
            "wrong marked index",
        )
        if count:
            require("blue.txt:1:5: v01 foo.bar" in obs["rows"][0], "wrong frozen first row")
        if name == "dense":
            key(run, "G")
            require(
                "blue.txt:500:6:" in snapshot(run, root, width, False)["rows"][-1],
                "missing last match",
            )
        if name == "guarded":
            key(run, EXPORT)
            wait(run, lambda s: "Unwritten changes" in s[-1])
        if name in ("focused", "insert", "paste", "mouse"):
            raw(
                run,
                {
                    "focused": b"\r\x13\x16",
                    "insert": b"iABC:abc\r",
                    "paste": b"\x1b[200~iDraft\x1b[201~",
                    "mouse": b"\x1b[<0;8;2M\x1b[<0;8;2m",
                }[name],
            )
            require(obs == snapshot(run, root, width, False), "input escaped")
        if name in ("again", "reload", "unload", "discard", "narrow", "resize", "twice"):
            key(run, "G")
            if name == "narrow":
                key(run, "resize-48-10")
            if name == "resize":
                key(run, "resize-104-30")
            key(run, "Escape")
            if name == "narrow":
                wait(run, lambda s: TITLE not in s[0])
            if name in ("unload", "reload"):
                command(run, "plugin-" + name + " project_search")
                intact(root, run)
                return
            if name in ("again", "twice", "discard"):
                begin(run, c)
                if name != "discard":
                    export(run)
                key(run, "Escape")
                if name == "discard":
                    wait(run, lambda s: not visible(s))
                    key(run, "C-w w")
                require(
                    snapshot(run, root, width, False)["selected"]
                    == (6 if name == "discard" else 1),
                    "bad replacement",
                )
                if name == "twice":
                    require(len({e["handle"] for e in exports(root)}) == 2, "wrong identity")
            else:
                key(run, "C-w w")
                wait(run, lambda s: TITLE in s[0])
        close_panel(root, run)
        if name in ("close-held", "close-timeout"):
            wait(run, lambda s: waiting.exists())
            if name == "close-held":
                release.touch()
            else:
                wait(run, lambda s: "timed out" in s[-1].lower() or "failed" in s[-1].lower())
                release.touch()
        intact(root, run, dirty)
        require(len(closes(root)) == 1, "duplicate close")
        if name in ("pending-toggle", "literal"):
            require(saved(root, vm)["regex"] is False, "lost mode")
        else:
            require(not state.exists(), "changed preferences")
        if name not in (
            "edit",
            "delayed-edit",
            "delayed-paste",
            "again",
            "twice",
            "discard",
            "literal",
            "clear",
        ):
            require(sum(e["kind"] == "result" for _, e in calls(root)) == 1, "rescanned results")
        require(not picker_history(root, vm), "unexpected picker history")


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
        print(m, len(results[m]), "panel and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
