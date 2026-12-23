"""Isolate history and stale selections in real editor processes and disposable homes."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_recall import WORK, ROOT, host, verify, require, fixed
from reference_recall import (
    case,
    opened,
    OLD,
    NEW,
    DEL,
    WORD,
    picker_history,
    history,
    frame,
    command,
    press,
    capture,
    wait,
    rows,
    status,
    visible,
    prompt,
    PICKER_KEY,
    TARGET,
    PLACEHOLDER,
)
from live_open import intercept, selections, change, returned, BAD, STALE, EARLY

HOLD = ["escape", "ctrl-c", "keys", "state-conflict"]
REPLACE = ["pending-" + p for p in EARLY]
INPUT = [
    "raw",
    "extended",
    "cancel",
    "cancel-c",
    "rapid",
    "paste",
    "delete",
    "edge",
    "draft",
    "cleared",
    "session",
    "reload",
    "search-only",
    "disabled",
    "hint",
    "small",
    "replace",
    "same",
    "restore",
    "history100",
    "spaces",
    "owner",
    "no-root",
    "root",
    "timer",
    "nonconsecutive",
    "both",
]
ALL = INPUT + REPLACE + HOLD + STALE + BAD


def raw(run, data):
    run("send-keys", "-t", "pilot", "-H", *(f"{b:02x}" for b in data))


def expect(run, text):
    shown = text or PLACEHOLDER

    def ok(s):
        label = status(s)
        return (
            visible(s)
            and prompt(s, True) == shown
            and (label == "Type to search" or label.endswith("matches") or label == "regex error")
        )

    return wait(run, ok)


def calls(root):
    for line in (root / ".trace").read_text().splitlines():
        when, msg = json.loads(line)
        val = msg.get("response", {}).get("value")
        if isinstance(val, dict) and "kind" in val:
            yield when, val


def cancelled(root, run, before):
    returned(run)
    time.sleep(0.10)
    screen = rows(run)
    require(
        "ink.txt" in screen[-2] and "1:1" in screen[-2] and "[+]" not in screen[-2],
        "source changed",
    )
    require("/2]" not in screen[-2] and "FORGED" not in str(screen), "selection escaped")
    if before is not None:
        require((root / ".state").read_bytes() == before, "history changed")


def exercise(exe, vm, name):
    c = case(name, entries=["start", WORD], both=name == "both")
    if name == "history100":
        c["entries"] = [f"term{i}" for i in range(100)]
    if name == "spaces":
        c["files"][TARGET] = "aa   orchid39  bb\n"
    persistent = name != "session"
    enabled = name not in ("search-only", "disabled")

    def setup(root, script, args):
        if name == "session":
            mode = "pass"
        elif name in HOLD:
            mode = "hold-select"
        elif name in REPLACE:
            mode = "hold-" + name[8:]
        else:
            mode = name
        intercept(root, args, vm, mode)
        if name in ("owner", "no-root", "root"):
            path = root / ".state"
            data = json.loads(path.read_bytes())
            owners = data["owners"]
            owners["other"] = {PICKER_KEY: {str(root): ["hidden-other"]}}
            store = owners["project_search"][PICKER_KEY]
            store["/else"] = ["unrelated"]
            if name == "no-root":
                store.pop(str(root.resolve()))
            if name == "root":
                args.extend(["--root", "lib"])
                store[str((root / "lib").resolve())] = ["opens"]
            path.write_text(json.dumps(data))

    with tempfile.TemporaryDirectory(dir=WORK) as outer:
        with opened(exe, c, vm, modify=setup, persist=persistent, navigate=enabled) as (root, run):
            before = (root / ".state").read_bytes() if persistent else None
            command(run, "ProjectSearch")
            capture(run, "")
            if name == "hint":
                text = str(rows(run)).lower()
                require("ctrl-h" in text and "ctrl-l" in text, "missing history hints")
            if name == "small":
                run("resize-window", "-t", "pilot", "-x", "48", "-y", "10")
                wait(run, lambda s: len(s) == 10 and visible(s))
            if not enabled:
                press(run, "abc")
                expect(run, "abc")
                if name == "search-only":
                    raw(run, b"\x08")
                    expect(run, "ab")
                else:
                    raw(run, b"\x0c")
                    time.sleep(0.12)
                    expect(run, "abc")
                press(run, "Escape")
                cancelled(root, run, before)
                return
            if name == "no-root":
                press(run, OLD)
                time.sleep(0.14)
                expect(run, "")
                press(run, "Escape")
                cancelled(root, run, before)
                return
            if name == "root":
                press(run, OLD)
                expect(run, "opens")
                press(run, "Escape")
                cancelled(root, run, before)
                return
            if name in REPLACE:
                press(run, OLD)
                wait(run, lambda s: (root / ".waiting").exists())
                press(run, OLD)
                press(run, "Enter")
                time.sleep(0.08)
                (root / ".release").touch()
                expect(run, "start")
                wait(run, lambda s: status(s) == "1 matches" and any("lib/:1:1" in r for r in s))
                require(not selections(root), "selected stale row")
                press(run, "Enter")
                require(frame(run, c, 0)["position"] == "1:1", "wrong replacement")
                require(picker_history(root, vm) == ["start", WORD, "start"], "missing repeat")
                return
            if name in ("session", "history100", "spaces"):
                typed = "   orchid39  " if name == "spaces" else WORD
                press(run, typed)
                capture(run, typed)
                press(run, "Enter")
                require(frame(run, c, 0)["file"] == "blue.txt", "missed typed choice")
                if persistent:
                    require(
                        picker_history(root, vm) == (c["entries"] + [typed])[-100:], "chronology"
                    )
                    require(history(root, vm)[0] == WORD, "plugin text not trimmed")
                command(run, "ProjectSearch")
                capture(run, "")
                press(run, OLD)
                capture(run, typed)
                press(run, "Escape")
                returned(run)
                if not persistent:
                    require(not (root / ".state").exists(), "unexpected persistence")
                return
            if name == "rapid":
                raw(run, b"\x08\x08\x0c")
            elif name == "extended":
                raw(run, b"\x1b[104;5u\x1b[104;5u\x1b[108;5u")
            elif name == "raw":
                raw(run, b"\x08")
            else:
                press(run, OLD)
            expect(run, WORD)
            if name in (
                "draft",
                "cleared",
                "paste",
                "delete",
                "restore",
                "replace",
                "edge",
                "same",
                "timer",
            ):
                if name == "draft":
                    press(run, "z")
                    expect(run, WORD + "z")
                    raw(run, b"\x08\x0c")
                    expect(run, WORD + "z")
                if name == "cleared":
                    for _ in WORD:
                        press(run, DEL)
                    expect(run, "")
                    press(run, NEW)
                    expect(run, "")
                if name == "paste":
                    raw(run, b"\x1b[200~z\nforbidden\x1b[201~")
                    expect(run, WORD + "z")
                    raw(run, b"\x08\x0c")
                    expect(run, WORD + "z")
                if name == "delete":
                    raw(run, b"\x7f")
                    expect(run, WORD[:-1])
                    press(run, NEW)
                    expect(run, WORD[:-1])
                if name == "restore":
                    press(run, NEW)
                    expect(run, "")
                    press(run, "Enter")
                    time.sleep(0.08)
                    require(visible(rows(run)), "stale choice")
                if name == "replace":
                    raw(run, b"\x08\x0d")
                    expect(run, "start")
                    require(not selections(root), "entered during recall")
                if name == "edge":
                    raw(run, b"\x08\x08\x0c")
                    expect(run, WORD)
                if name == "same":
                    raw(run, b"\x08")
                    expect(run, "start")
                    seqs = [v["seq"] for _, v in calls(root) if v["kind"] == "query"]
                    press(run, OLD)
                    time.sleep(0.25)
                    require(
                        any(v["seq"] > max(seqs) for _, v in calls(root) if v["kind"] == "query"),
                        "no endpoint update",
                    )
                if name == "timer":
                    events = list(calls(root))
                    q = next(v for _, v in events if v["kind"] == "query")
                    require(
                        q["query"] == WORD
                        and any(v["kind"] == "timer" and v["seq"] == q["seq"] for _, v in events),
                        "bypassed debounce",
                    )
                press(run, "Escape")
                cancelled(root, run, before)
                return
            if name in STALE:
                with change(root, Path(outer), name):
                    press(run, "Enter")
                    cancelled(root, run, None if name == "private" else before)
                    if name == "private":
                        require(
                            (root / TARGET).read_bytes() == before
                            and not (root / ".state").exists(),
                            "private state changed",
                        )
                    require("Cannot open result" in rows(run)[-1], "stale target not reported")
                if name == "ignore":
                    (root / ".ignore").write_text(c["files"][".ignore"])
                return
            if name in ("cancel", "cancel-c", "hint", "small", "reload"):
                press(run, "C-c" if name == "cancel-c" else "Escape")
                cancelled(root, run, before)
                if name == "reload":
                    command(run, "plugin-reload project_search")
                    wait(run, lambda s: "Loaded project_search" in s[-1])
                    command(run, "ProjectSearch")
                    capture(run, "")
                    press(run, OLD)
                    expect(run, WORD)
                    press(run, "Escape")
                    cancelled(root, run, before)
                return
            if name in ("nonconsecutive", "both"):
                press(run, OLD)
                expect(run, "start")
            press(run, "C-s" if name == "both" else "Enter")
            if name in HOLD:
                wait(run, lambda s: (root / ".waiting").exists())
                if name == "state-conflict":
                    (root / ".state").write_bytes(b"external")
                    before = b"external"
                else:
                    raw(run, {"escape": b"\x1b", "ctrl-c": b"\x03", "keys": b"\x08\x0c\x7f"}[name])
                time.sleep(0.16)
                (root / ".release").touch()
                if name != "keys":
                    cancelled(root, run, before)
                    return
            if name in BAD:
                cancelled(root, run, before)
                return
            final = frame(run, c, 2 if name == "both" else 0)
            require(final["file"] == "blue.txt", "result not opened")
            require(len(selections(root)) == 1, "wrong selection count")
            target = "start" if name in ("both", "nonconsecutive") else WORD
            require(history(root, vm) == [target, "cobalt"], "project history")
            expected = c["entries"] + (["start"] if name == "nonconsecutive" else [])
            require(picker_history(root, vm) == expected, "wrong recalled history")
            if name == "owner":
                owners = json.loads((root / ".state").read_bytes())["owners"]
                require(
                    owners["other"][PICKER_KEY][str(root)] == ["hidden-other"]
                    and owners["project_search"][PICKER_KEY]["/else"] == ["unrelated"],
                    "other history changed",
                )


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
    require(len(set(ALL)) == len(ALL), "duplicate test")
    results = {}
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(pool.map(lambda n: check(host.program(m), host.worker(m), n), ALL))
        print(m, len(results[m]), "history, isolation and stale result checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
