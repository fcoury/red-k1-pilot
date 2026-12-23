"""Exercise the worker, delayed turns, stale choices, grant boundaries and recovery in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_preview import WORK, ROOT, host, fixed, verify, require
from reference_preview import (
    sample,
    opened,
    DOT,
    ALT,
    F4,
    TOGGLE,
    TARGET,
    SOURCE,
    OLD,
    NEW,
    NEXT,
    DEL,
    key,
    wait,
    rows,
    visible,
    frame,
    status,
    prompt,
    read,
    history,
    picker_history,
    saved,
    command,
    capture,
    badge,
)
from live_open import change, STALE, selections
from live_recall import raw, calls
from live_literal import begin, close, intact

INITIAL = ["initial-" + x for x in "key label action unknown null array missing".split()]
BAD = [
    "bad-" + x
    for x in "id call seq handle turn request_id count status index visible type float missing unknown nested effect method crash stale".split()
]
PENDING = ["pending-" + x for x in ("query", "timer", "first", "result", "toggle")]
HOLD = "escape ctrl-c move replace reverse third resize history mode timeout enter below right cancel-enter change-enter".split()
CONTROL = "raw csi f4-ss3 f4-tilde burst empty miss invalid hidden-query no-refresh first-hidden restore preview-only hint smallest dirty reload literal recall no-state dense lie-timer lie-toggle".split()
ALL = CONTROL + PENDING + HOLD + INITIAL + BAD + STALE


def relay(root, args, vm, mode):
    path = root / ".relay"
    path.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_preview.py").read_text()
    )
    path.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(name=mode, worker=str(vm))))
    args[1] = str(path)


def events(root):
    return [event for _, event in calls(root)]


def view(run, shown, line=1, query=DOT, limit=18):
    def ready(s):
        if (
            not visible(s)
            or prompt(s, True) != query
            or not status(s).startswith(f"{limit} matches")
        ):
            return False
        try:
            obs = read(s, True)
        except ValueError:
            return False
        return obs["selected"] == [line, 1 if query.startswith("v") else 5] and (
            obs["preview"] == [f"v{line:02} foo.bar"] if shown else not obs["preview"]
        )

    return wait(run, ready)


def acknowledged(root, run, turn=1):
    wait(run, lambda s: sum(e["kind"] == "preview" for e in events(root)) >= turn)
    time.sleep(0.10)


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


def exercise(exe, vm, name):
    split = name in ("hint", "smallest", "below", "right", "preview-only")
    c = sample(
        name,
        both=split and name != "preview-only",
        navigate=name != "preview-only",
        grant=name in ("mode", "pending-toggle", "literal", "lie-toggle", "hint", "smallest"),
        entries=["v02", DOT] if name in ("history", "recall") else [],
        count=500 if name == "dense" else 18,
    )
    if name == "other-line":
        c["files"][TARGET] += "end\n"

    def setup(root, script, args):
        mode = "hold-" + name[8:] if name in PENDING else "hold-preview" if name in HOLD else name
        relay(root, args, vm, mode)

    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        with opened(exe, c, vm, modify=setup, persist=name != "no-state") as (root, run):
            state = root / ".state"
            before = state.read_bytes() if state.exists() else None
            if name in INITIAL:
                command(run, "ProjectSearch")
                wait(
                    run, lambda s: any(w in s[-1].lower() for w in ("invalid", "failed", "denied"))
                )
                intact(root, run, before)
                return
            if name == "dirty":
                key(run, "iDraft<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
            begin(run)
            if name == "hint":
                hint = str(rows(run)).lower()
                require(
                    all(
                        k in hint
                        for k in (
                            "alt-p",
                            "f4",
                            "ctrl-h",
                            "ctrl-l",
                            "ctrl-s",
                            "ctrl-v",
                            "alt-r",
                            "enter",
                            "esc",
                        )
                    ),
                    "incomplete hints",
                )
            if name == "smallest":
                key(run, "resize-48-10")
                require("f4" in str(rows(run)).lower(), "missing narrow hint")
            if name == "empty" or name == "hidden-query" or name == "lie-timer":
                key(run, F4)
                acknowledged(root, run)
            if name in ("miss", "invalid"):
                q = "never444" if name == "miss" else "["
                key(run, q)
                capture(run, q)
                key(run, ALT)
                acknowledged(root, run)
                capture(run, q)
                raw(run, b"\x7f" * len(q))
                capture(run, "")
            if name == "pending-toggle":
                key(run, TOGGLE)
            else:
                key(run, DOT)
            if name == "lie-timer":
                intact(root, run, before)
                return
            if name in PENDING:
                wait(run, lambda s: (root / ".waiting").exists())
                if name == "pending-toggle":
                    key(run, DOT)
                raw(run, b"\x1bp\r")
                time.sleep(0.1)
                (root / ".release").touch()
                view(run, False)
                acknowledged(root, run)
                require(not selections(root), "premature selection")
                if name == "pending-toggle":
                    require(saved(root, vm)["regex"] is False, "lost mode")
                    before = state.read_bytes()
                key(run, F4)
                view(run, True)
                close(run)
                intact(root, run, before)
                return
            if name in ("empty", "hidden-query", "miss", "invalid"):
                view(run, False)
                data = events(root)
                requests = [v for v in data if v["kind"] == "result" and v["result"]["items"]]
                require(len(requests) == 1, "restarted hidden scan")
                result = requests[0]["result"]
                require(
                    result["preview_enabled"] is False
                    and all(r["preview"] is None and r["data"]["preview"] for r in result["items"]),
                    "wrong hidden projection",
                )
                key(run, ALT)
                view(run, True)
                close(run)
                intact(root, run, before)
                return
            if name == "first-hidden":
                # A completed query is observed here. The first-only state is
                # separately tested by the pending-first relay.
                view(run, True)
                key(run, F4)
                view(run, False)
                key(run, DEL)
                view(run, False, query=DOT[:-1])
                require(
                    [e for e in events(root) if e["kind"] == "first"][-1]["item"]["preview"]
                    is None,
                    "first leaked",
                )
                close(run)
                return
            if name == "dense":
                wait(run, lambda s: status(s).startswith("500 matches"))
                key(run, ALT)
                acknowledged(root, run)
                key(run, NEXT)
                view(run, False, 14, limit=500)
                key(run, F4)
                view(run, True, 14, limit=500)
                close(run)
                return
            if name == "smallest":
                # A 48×10 terminal reserves the divider but has no preview
                # line. Hiding the preview still frees the second result.
                require(len(read(view(run, False), True)["items"]) == 1, "extra narrow row")
                key(run, ALT)
                acknowledged(root, run)
                require(len(read(view(run, False), True)["items"]) == 2, "missing narrow row")
                key(run, F4)
                acknowledged(root, run, 2)
                require(len(read(view(run, False), True)["items"]) == 1, "wrong restore")
                key(run, "resize-80-24")
                view(run, True)
                close(run)
                intact(root, run, before)
                return
            view(run, True)
            if name in ("raw", "csi", "f4-ss3", "f4-tilde", "burst"):
                raw(
                    run,
                    {
                        "raw": b"\x1bp",
                        "csi": b"\x1b[112;3u",
                        "f4-ss3": b"\x1bOS",
                        "f4-tilde": b"\x1b[14~",
                        "burst": b"\x1bp" * 7,
                    }[name],
                )
            else:
                key(run, ALT)
            if name in BAD:
                if name == "bad-stale":
                    view(run, False)
                    key(run, F4)
                intact(root, run, before)
                require("failed" in rows(run)[-1].lower(), "forged reply")
                return
            if name in HOLD:
                wait(run, lambda s: (root / ".waiting").exists())
                if name == "timeout":
                    intact(root, run, before)
                    return
                if name == "escape":
                    key(run, "Escape")
                if name == "ctrl-c":
                    key(run, "C-c")
                if name == "move":
                    key(run, "Down")
                if name == "replace":
                    key(run, "x")
                if name == "reverse":
                    key(run, F4)
                if name == "third":
                    raw(run, b"\x1bp\x1bp")
                if name == "history":
                    raw(run, b"\x08\x08")
                if name == "mode":
                    key(run, TOGGLE)
                if name == "resize":
                    key(run, "resize-86-28")
                if name in ("enter", "below", "right", "cancel-enter", "change-enter"):
                    key(run, "Down")
                    key(run, {"below": "C-s", "right": "C-v"}.get(name, "Enter"))
                    if name == "cancel-enter":
                        key(run, "C-c")
                time.sleep(0.14)
                require(not selections(root), "opened ahead of callback")
                if name == "change-enter":
                    with change(root, Path(tmp), "changed"):
                        (root / ".release").touch()
                        intact(root, run, before)
                    return
                (root / ".release").touch()
                if name in ("escape", "ctrl-c", "cancel-enter"):
                    intact(root, run, before)
                    return
                if name in ("enter", "below", "right"):
                    final = frame(run, c, 0 if name == "enter" else 2)
                    require(
                        final["file"] == "blue.txt"
                        and final["position"] == "2:5"
                        and len(selections(root)) == 1
                        and history(root, vm) == [DOT],
                        "lost queued selection",
                    )
                    return
                if name == "replace":
                    wait(run, lambda s: status(s) == "0 matches" and prompt(s, True) == DOT + "x")
                    key(run, DEL)
                if name == "mode":
                    wait(run, lambda s: badge(s) and status(s) == "18 matches")
                    before = state.read_bytes()
                if name == "history":
                    view(run, False, 2, "v02", 1)
                else:
                    view(run, name == "reverse", 2 if name == "move" else 1)
                close(run)
                intact(root, run, before)
                return
            view(run, False)
            acknowledged(root, run)
            if name in STALE:
                with change(root, Path(tmp), name):
                    key(run, "Enter")
                    intact(root, run, None if name == "private" else before)
                    require("Cannot open result" in rows(run)[-1], "stale match opened")
                    if name == "private":
                        require((root / TARGET).read_bytes() == before, "state changed")
                if name == "ignore":
                    (root / ".ignore").write_text(c["files"][".ignore"])
                return
            if name == "preview-only":
                raw(run, b"\r\x13\x16")
                time.sleep(0.12)
                view(run, False)
                require(not selections(root), "opened without grant")
            if name in ("literal", "lie-toggle"):
                key(run, TOGGLE)
                if name == "lie-toggle":
                    intact(root, run, before)
                    return
                wait(run, lambda s: badge(s) and status(s) == "18 matches")
                view(run, False)
                before = state.read_bytes()
            if name == "recall":
                key(run, OLD)
                view(run, False)
                key(run, NEW)
                view(run, False)
            key(run, F4)
            view(run, True)
            if name == "no-refresh":
                kinds = [v["kind"] for v in events(root)]
                require(
                    kinds[-2:] == ["preview", "preview"]
                    and kinds.count("timer") == 1
                    and kinds.count("result") == 1,
                    "rescanned",
                )
            if name in ("restore", "reload"):
                key(run, F4)
                view(run, False)
                close(run)
                if name == "reload":
                    command(run, "plugin-reload project_search")
                    wait(run, lambda s: "Loaded project_search" in s[-1])
                begin(run)
                key(run, DOT)
                view(run, True)
            close(run)
            intact(root, run, before, name == "dirty")
            if name == "no-state":
                require(not state.exists(), "unexpected storage")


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
        print(m, len(results[m]), "preview and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
