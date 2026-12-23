"""Independent controls for focus, changed rows, authority and guest intent."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_activate import WORK, host, fixed, verify, require, environment
from reference_activate import (
    case,
    opened,
    red,
    PROFILES,
    rows,
    key,
    wait,
    reveal,
    command,
    visible,
    history,
    picker_history,
    TITLE,
    GRANT,
    FLAG,
    DOT,
    TARGET,
    SOURCE,
    EXPORT,
    begin,
    export,
    F4,
)
from live_activate import relay, requests, source, success, dismiss, close, raw

COMMON = "return stacked left right header ignore-query repeat-id hidden-cursor last-again narrow-focus".split()
CALL = 'red.editor.open_location(util.get(item, "data", "location"), "current")'
MUTANTS = {
    "none": "",
    "twice": CALL + "\n" + CALL,
    "wrong-line": "item.data.location.line = 4\n" + CALL,
    "wrong-path": "item.data.location.path = '/other'\n" + CALL,
    "split": CALL.replace('"current"', '"vertical"'),
    "warn": "red.ui.warn('UNEXPECTED')\n" + CALL,
    "return-error": CALL + "\nreturn nil,{code='failure'}",
    "nested": "red.editor.set_cursor_position(4,3)\n" + CALL,
    "storage": "red.storage.set('filters',{})\n" + CALL,
    "wrong-index": "red.editor.open_location(red.state.items[1].data.location, 'current')",
}
SCAN = "--grant-project-search"
PANEL = "--grant-project-panel"
OPEN = "--grant-project-open"
GRANTS = [SCAN, GRANT, PANEL, GRANT, OPEN, GRANT]
ARGS = {
    "absent": ([FLAG], "requires OWNER/COMMAND"),
    "bad-name": ([FLAG, "ProjectSearch"], "requires OWNER/COMMAND"),
    "no-open": ([*GRANTS[:4], FLAG, GRANT], "requires --grant-project-panel"),
    "no-export": ([SCAN, GRANT, OPEN, GRANT, FLAG, GRANT], "requires --grant-project-panel"),
    "no-search": ([*GRANTS[2:], FLAG, GRANT], "requires --grant-project-search"),
    "duplicate": ([*GRANTS, FLAG, GRANT, FLAG, GRANT], "Duplicate project panel open grant"),
    "wrong-owner": ([*GRANTS, FLAG, "other/ProjectSearch"], "same OWNER/COMMAND"),
    "wrong-command": ([*GRANTS, FLAG, "project_search/Other"], "same OWNER/COMMAND"),
}
KEYS = {
    "down-lf": (b"\n\r", 2),
    "up-vt": (b"j\x0b\r", 1),
    "ctrl-g": (b"j\x07\r", 1),
    "down-csi": (b"\x1b[106;5u\r", 2),
    "up-csi": (b"j\x1b[107;5u\r", 1),
    "home-csi": (b"j\x1b[103;5u\r", 1),
    "plain-csi": (b"\x1b[13u", 1),
    "plain-one": (b"\x1b[13;1u", 1),
}
CANCEL_KEYS = {
    "burst-p": b"\r\x1bp",
    "csi-escape": b"\r\x1b[27u",
    "escape-one": b"\r\x1b[27;1u",
    "csi-cc": b"\r\x1b[99;5u",
    "escape-paste": b"\r\x1b[27up",
}
COMMON.extend(KEYS)
IGNORED = {
    "ctrl-j": b"\n",
    "csi-shift": b"\x1b[13;2u",
    "ctrl-enter": b"\x1b[13;5u",
    "home": b"\x1b[H",
    "f4": b"\x1bOS",
}
BURST = {
    **CANCEL_KEYS,
    "pending-small-escape-csi": b"\r",
    "pending-small-control-csi": b"\r",
    "immediate-escape": b"\r\x1b",
    "immediate-control": b"\r\x03",
    "pending-small": b"\r",
    "pending-small-cc": b"\r",
    "cancel-close": b"\rq",
}
ALL = COMMON + list(MUTANTS) + list(ARGS) + list(IGNORED) + list(BURST)


def exercise(exe, vm, name):
    if name in ARGS:
        flags, reason = ARGS[name]
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            result = subprocess.run(
                [exe, *flags],
                cwd=d,
                env=environment(Path(d)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=5,
            )
            require(result.returncode and reason in result.stderr.decode(), "invalid grant")
        return

    def setup(root, script, args):
        if name in MUTANTS:
            text = script.read_text()
            start, sep, end = text.partition("function M.export_panel_event")
            require(end.count(CALL) == 1, "source drift")
            script.write_text(start + sep + end.replace(CALL, "do\n" + MUTANTS[name] + "\nend"))
        if name in BURST or name in IGNORED:
            relay(root, args, vm, "hold" if name.startswith("pending") else name)

    opts = {}
    if name in ("left", "right", "stacked"):
        opts.update(both=True, dismiss="C-s" if name == "stacked" else "C-v")
    if name == "left":
        opts.update(before=["Down", "Down", "Down"])
    if name == "hidden-cursor":
        opts.update(before=[F4, "Down", "Down"])
    if name == "narrow-focus":
        opts.update(width=64)
    if name == "header":
        opts.update(body="header\nhello\n  foo.bar\n foo.bar\n")
    if name == "ignore-query":
        opts.update(after=["x"])
    if name == "repeat-id":
        opts.update(after=["x", "BSpace", EXPORT])
    c = case(name, **opts)
    with opened(exe, c, vm, modify=setup) as (root, run):
        reveal(run, c)
        if name in KEYS:
            stroke, row = KEYS[name]
            raw(run, stroke)
            wait(
                run,
                lambda s: "blue.txt" in s[-2]
                and s[-2].strip().endswith(f" {row}:5")
                and TITLE in s[0],
            )
            close(run)
            require(
                not history(root, vm) and not picker_history(root, vm), "activation wrote history"
            )
            return
        if name in IGNORED:
            raw(run, IGNORED[name])
            time.sleep(0.17)
            require(not requests(root), "unexpected activation")
            source(run)
            close(run)
            return
        if name in BURST:
            raw(run, BURST[name])
            if name.startswith("pending"):
                wait(run, lambda s: (root / ".waiting").exists())
                key(run, "resize-40-8")
                wait(run, lambda s: "Resize" in str(s))
                if name.endswith("-csi"):
                    raw(run, b"\x1b[99;5u" if "control" in name else b"\x1b[27u")
                else:
                    key(run, "C-c" if name.endswith("cc") else "Escape")
                time.sleep(0.13)
                (root / ".release").touch()
                time.sleep(0.18)
                key(run, "resize-120-24")
            time.sleep(0.36)
            source(run)
            require(len(requests(root)) <= 1 and not (root / ".state").exists(), "escaped intent")
            if name == "cancel-close":
                wait(run, lambda s: TITLE not in s[0])
            else:
                dismiss(run)
            return
        key(run, "j")
        key(run, "Enter")
        if name in MUTANTS:
            wait(run, lambda s: TITLE not in s[0] and "failed" in s[-1].lower())
            source(run)
            require(
                "UNEXPECTED" not in str(rows(run)) and not (root / ".state").exists(),
                "guest effect",
            )
            command(run, "ProjectSearch")
            wait(run, lambda s: "Unknown plugin command" in s[-1])
            return
        time.sleep(0.18)
        if name == "ignore-query":
            source(run)
            close(run)
            return
        split = c["both"]
        pos = "4:2" if name == "header" else "2:5"
        wait(run, lambda s: TITLE in s[0] and "blue.txt" in s[-2] and pos in s[-2])
        if split:
            require("[2/2]" in rows(run)[-2], "split lost")
        if name == "return":
            dismiss(run)
            key(run, "C-w w")
            time.sleep(0.15)
        key(run, "G" if name == "last-again" else "g")
        key(run, "Enter")
        expected = "6:5" if name == "last-again" else "3:3" if name == "header" else "1:5"
        wait(run, lambda s: TITLE in s[0] and "blue.txt" in s[-2] and expected in s[-2])
        close(run)
        require(
            history(root, vm) == ([DOT] if split else []) and not picker_history(root, vm),
            "activation wrote history",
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
