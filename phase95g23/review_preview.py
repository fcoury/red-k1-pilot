"""Reproduce preview paging, tiny layouts, malformed callbacks and rapid actions."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_preview import WORK, host, verify, require, fixed
from reference_preview import (
    sample,
    opened,
    red,
    PROFILES,
    DOT,
    ALT,
    F4,
    NEXT,
    TOGGLE,
    TARGET,
    key,
    rows,
    wait,
    read,
    visible,
    status,
    frame,
    history,
    picker_history,
    command,
    capture,
)
from live_preview import begin, close, relay, raw, intact, events, view, change

LAYOUT = ["size-48-10", "size-99-10", "size-100-10", "size-80-11", "size-48-12"]
PAGES = {
    "forward": ([ALT, "C-f"], 14),
    "back": ([F4, NEXT, "C-b"], 1),
    "kept": (["C-f", "C-b"], 1),
    "reverse": ([ALT, "C-f", F4, "C-b"], 14),
    "down-first": (["Down", F4, "C-f"], 15),
    "clamp": ([F4, "C-f", "C-f", "C-f", "C-f"], 47),
    "resume": ([NEXT, ALT, "C-f", "C-b", F4], 7),
}
BURST = {
    "burst-forward": ([ALT, "C-f", "Enter"], 14),
    "burst-alt": ([ALT, "Down", "Enter"], 2),
    "burst-hide": ([F4, "Down", ALT, F4, "C-s"], 2),
    "burst-restore": ([ALT, F4, NEXT, "C-v"], 7),
}
COMMON = LAYOUT + list(PAGES) + list(BURST)
UPDATE = "red.ui.update_picker_items(handle, red.state.items)"
GUEST = {
    "extra": ('label = "Toggle preview"', 'label = "Toggle preview", extra = 1'),
    "duplicate": ('key = "Ctrl-q"', 'key = "Ctrl-q / F4"'),
    "missing-badges": (
        "red.ui.update_picker_badges(handle, M.badges())",
        "if red.state.preview then red.ui.update_picker_badges(handle, M.badges()) end",
    ),
    "sparse": (
        UPDATE,
        "if not red.state.preview then red.ui.update_picker_items(handle,{nil,{},{},{}}) else "
        + UPDATE
        + " end",
    ),
    "foreign": (
        UPDATE,
        "if not red.state.preview then red.state.items[10] = red.state.items[1] end\n    " + UPDATE,
    ),
    "wrong-id": (
        UPDATE,
        'if not red.state.preview then red.state.items[1].id="other" end\n    ' + UPDATE,
    ),
    "wrong-mode": ("red.state.preview = not red.state.preview", "red.state.preview = true"),
}
STALE = ["changed", "replacement", "symlink", "private", "ignore", "removed"]
OTHER = [
    "long",
    "delayed-reverse",
    "delayed-cancel",
    "csi-forward",
    "csi-back",
    "unbound",
    "unbound-split",
    "bad-csi",
    "hidden-miss",
]
ALL = COMMON + list(GUEST) + STALE + OTHER


def exercise(exe, vm, name):
    if name in COMMON:
        c = sample(name, count=47, both=True, grant=True)
        with opened(exe, c, vm) as (root, run):
            begin(run)
            key(run, DOT)
            capture(run, DOT)
            if name in LAYOUT:
                _, w, h = name.split("-")
                key(run, f"resize-{w}-{h}")
                time.sleep(0.18)
                for i in range(3):
                    s = read(rows(run), vm)
                    hidden = i == 1
                    room = int(w) >= 100 or int(h) > 10
                    content = (int(h) - 2) * 80 // 100 - 4
                    expected = content if hidden or int(w) >= 100 else content // 2
                    require(
                        len(s["items"]) == expected and bool(s["preview"]) == (room and not hidden),
                        str(s),
                    )
                    require(s["selected"] == [2 if i == 2 else 1, 5], "selection drift")
                    if i == 2:
                        break
                    if hidden:
                        key(run, "Down")
                    key(run, F4)
                    time.sleep(0.2)
                key(run, "resize-80-24")
                wait(run, lambda s: "v02 foo.bar" in read(s, vm)["preview"])
                close(run)
                return
            if name in PAGES:
                gestures, line = PAGES[name]
                for gesture in gestures:
                    run("send-keys", "-t", "pilot", gesture)
                    time.sleep(0.16)
                require(read(rows(run), vm)["selected"] == [line, 5], "incorrect page")
                accept = "Enter"
                key(run, accept)
            else:
                keys, line = BURST[name]
                accept = keys[-1]
                run("send-keys", "-t", "pilot", *keys)
            final = frame(run, c, 0 if accept == "Enter" else 2)
            require(final["file"] == "blue.txt" and final["position"] == f"{line}:5", str(final))
            require(
                history(root, vm) == [DOT]
                and picker_history(root, vm) == ([DOT] if accept == "Enter" else []),
                "wrong history",
            )
        return

    def setup(root, script, args):
        if name in GUEST:
            old, new = GUEST[name]
            src = script.read_text()
            require(src.count(old) == 1, "missing mutation")
            script.write_text(src.replace(old, new))
        if name.startswith("unbound"):
            src = script.read_text()
            script.write_text(
                "\n".join(r for r in src.splitlines() if 'key = "Alt-p / F4"' not in r) + "\n"
            )
        if name.startswith("delayed"):
            relay(root, args, vm, "hold-preview")

    c = sample(
        name,
        count=4 if name in GUEST else 18,
        navigate=name not in GUEST,
        both=name in ("unbound-split", "delayed-reverse", "delayed-cancel"),
    )
    if name == "long":
        c["files"][TARGET] = "".join(f"v{i:02} foo.bar\n" for i in range(1, 100)) + "tail\n" * 25000
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        with opened(exe, c, vm, modify=setup) as (root, run):
            previous = (root / ".state").read_bytes()
            if name in ("extra", "duplicate"):
                command(run, "ProjectSearch")
                wait(run, lambda s: "failed" in s[-1].lower())
                intact(root, run, previous)
                return
            begin(run)
            key(run, DOT)
            capture(run, DOT)
            if name in GUEST:
                key(run, ALT)
                intact(root, run, previous)
                require("failed" in rows(run)[-1].lower(), "malformed guest passed")
                return
            if name.startswith("unbound") or name == "bad-csi":
                if name == "bad-csi":
                    raw(run, b"\x1b[112;5u\x1b[112;3:3u")
                else:
                    key(run, F4)
                time.sleep(0.2)
                view(run, True)
                close(run)
                intact(root, run, previous)
                return
            if name.startswith("delayed"):
                key(run, ALT)
                wait(run, lambda s: (root / ".waiting").exists())
                run("send-keys", "-t", "pilot", "Down", "F4", "C-v", "Down")
                if name == "delayed-cancel":
                    key(run, "C-c")
                time.sleep(0.15)
                (root / ".release").touch()
                if name == "delayed-cancel":
                    intact(root, run, previous)
                    require(
                        not any(e["kind"] == "select" for e in events(root)),
                        "cancelled selection sent",
                    )
                else:
                    require(frame(run, c, 2)["position"] == "2:5", "queued wrong match")
                    seq = [e for e in events(root) if e["kind"] in ("select", "preview")]
                    require(
                        [e["kind"] for e in seq] == ["preview", "preview", "select"]
                        and seq[-1]["index"] == 2,
                        "wrong order",
                    )
                return
            key(run, F4)
            view(run, False, limit=99 if name == "long" else 18)
            if name in STALE:
                with change(root, Path(tmp), name):
                    key(run, ALT)
                    view(run, True)
                    require("outside-marker" not in str(rows(run)), "reopened stale path")
                    key(run, "Enter")
                    intact(root, run, None if name == "private" else previous)
                    require("Cannot open result" in rows(run)[-1], "accepted stale path")
                if name == "ignore":
                    (root / ".ignore").write_text(c["files"][".ignore"])
                return
            if name == "hidden-miss":
                key(run, "none")
                wait(run, lambda s: status(s) == "0 matches")
                key(run, "Enter")
                time.sleep(0.14)
                require(visible(rows(run)), "stale row")
            elif name == "long":
                key(run, NEXT)
                view(run, False, 14, limit=99)
                key(run, F4)
                view(run, True, 14, limit=99)
            else:
                raw(run, b"\x1b[102;5u")
                view(run, False, 14)
                if name == "csi-back":
                    raw(run, b"\x1b[98;5u")
                    view(run, False)
            close(run)
            intact(root, run, previous)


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
