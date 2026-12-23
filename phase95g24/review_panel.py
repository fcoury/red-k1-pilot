"""Retain independent review reproductions and controls for panel export."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panel import WORK, host, fixed, verify, require, environment
from reference_panel import (
    example,
    panel,
    red,
    PROFILES,
    rows,
    key,
    wait,
    visible,
    history,
    picker_history,
    command,
    begin,
    export,
    record,
    F4,
    TITLE,
    GRANT,
    EXPORT,
)
from live_panel import relay, raw, close_panel

SHORT = {
    "wide-12": (120, 12, False),
    "wide-14": (120, 14, False),
    "wide-16": (110, 16, False),
    "compact-11": (104, 11, False),
    "hidden-10": (120, 10, True),
    "hidden-11": (80, 11, True),
}
COMMON = ["split-120", "split-140", "split-120-light", "split-140-light", *SHORT]
CANCEL = {
    f"{prefix}-{which}-{cancel}": (prefix, accept, stop)
    for prefix in ("control", "held", "burst")
    for which, accept in (("here", b"\r"), ("below", b"\x13"), ("right", b"\x16"))
    for cancel, stop in (("escape", b"\x1b"), ("cc", b"\x03"))
}
UPDATE = 'red.ui.update_panel("project-search-results", rows)'
CLOSE = 'red.ui.close_panel("project-search-results")'
DUP = ('key = "Alt-i"', 'key = "CTRL-Q"')
GUEST = {
    "fraction": (UPDATE, "rows[1.5]={}\n" + UPDATE),
    "math": (
        UPDATE,
        "local old=math.type\nmath.type=function(k) if k==1.5 then return 'integer' else return old(k) end end\nrows[1.5]={}\n"
        + UPDATE,
    ),
    "duplicate": DUP,
    "lower": DUP,
    "export-effect": (UPDATE, 'red.ui.message("UNEXPECTED")\n' + UPDATE),
    "abort": (UPDATE, 'red.ui.message("UNEXPECTED")\nerror("abort")'),
    "close-effect": (CLOSE, CLOSE + '\nred.ui.message("UNEXPECTED")'),
    "close-duplicate": (CLOSE, CLOSE + "\n" + CLOSE),
    "close-missing": (CLOSE, ""),
}
FLAG = "--grant-project-panel"
SEARCH = "--grant-project-search"
ARGS = {
    "missing": ([FLAG], "requires OWNER/COMMAND"),
    "missing-owner": ([FLAG, "ProjectSearch"], "requires OWNER/COMMAND"),
    "only": ([FLAG, GRANT], "requires --grant-project-search"),
    "duplicate-grant": ([FLAG, GRANT, FLAG, GRANT], "Duplicate project panel grant"),
    "mismatch": ([SEARCH, GRANT, FLAG, "other/ProjectSearch"], "same OWNER/COMMAND"),
    "wrong-command": ([FLAG, "project_search/Other", SEARCH, GRANT], "same OWNER/COMMAND"),
}
ALL = COMMON + list(CANCEL) + list(GUEST) + list(ARGS)


def exercise(exe, vm, name):
    if name in SHORT:
        width, height, hide = SHORT[name]
        c = example(
            name, "j", "k", width=width, height=height, count=32, before=[F4] if hide else []
        )
        data = record(exe, c, vm)
        require(data["picker"]["visible"] and data["picker"]["title"], "covered title")
        require(data["picker"]["status"] == "32 matches", "lost count")
        require([v["selected"] for v in data["views"]] == [1, 2, 1], "lost navigation")
        return
    if name in ARGS:
        opts, reason = ARGS[name]
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            result = subprocess.run(
                [exe, *opts],
                cwd=d,
                env=environment(Path(d)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(
                result.returncode and reason in result.stderr.decode(),
                "grant accepted or wrong error",
            )
        return

    def setup(root, script, args):
        if name in GUEST:
            before = script.read_text()
            src = before.replace(*GUEST[name], 1)
            require(src != before, "ineffective mutant")
            if name == "lower":
                src = (
                    'local low=string.lower\nstring.lower=function(k) if k=="CTRL-Q" then return "alt-i" else return low(k) end end\n'
                    + src
                )
            script.write_text(src)
        if name.startswith("held-"):
            relay(root, args, vm, "hold-panel")

    width = int(name.split("-")[1]) if name in COMMON else 120
    c = example(name, navigate=True, both=True, width=width, light=name.endswith("-light"))
    with panel(exe, c, vm, modify=setup) as (root, run):
        if name in COMMON:
            begin(run, c)
            export(run)
            key(run, "C-v")

            def together(s):
                line = s[0]
                return (
                    not visible(s)
                    and TITLE in line
                    and "amber kite" in line
                    and "v01 foo.bar" in line
                    and "│" in line
                    and line.index(TITLE) == width - 64
                    and "blue.txt" in s[-2]
                    and "1:5" in s[-2]
                )

            wait(run, together)
            key(run, "Escape")
            time.sleep(0.14)
            require(together(rows(run)), "split or panel disappeared on blur")
            key(run, "C-w w")
            time.sleep(0.14)
            require(together(rows(run)), "split disappeared on focus")
            key(run, "q")
            wait(
                run, lambda s: TITLE not in s[0] and "v01 foo.bar" in s[0] and "amber kite" in s[0]
            )
            return
        if name in CANCEL:
            # Original Red finishes selection synchronously. K1 also has a
            # cancellation window until the asynchronous opening commits.
            begin(run, c)
            prefix, accept, stop = CANCEL[name]
            if prefix == "held":
                key(run, EXPORT)
                wait(run, lambda s: (root / ".waiting").exists())
            raw(run, (b"\x11" if prefix == "burst" else b"") + accept + stop)
            if prefix == "held":
                time.sleep(0.12)
                (root / ".release").touch()
            wait(run, lambda s: not visible(s))
            time.sleep(0.18)
            s = rows(run)
            require(
                "ink.txt" in s[-2] and "1:1" in s[-2] and "/2]" not in s[-2],
                "cancelled selection opened",
            )
            require(
                not history(root, vm) and not picker_history(root, vm),
                "cancelled choice wrote history",
            )
            if prefix != "control":
                require(TITLE in s[0], "lost acknowledged export")
                if prefix == "held":
                    close_panel(root, run)
                else:
                    key(run, "q")
                    wait(run, lambda s: TITLE not in s[0])
            return
        if name in ("duplicate", "lower"):
            command(run, "ProjectSearch")
        else:
            begin(run, c)
            if name.startswith("close-"):
                export(run)
                key(run, "Escape")
                wait(run, lambda s: not visible(s) and TITLE in s[0])
                key(run, "q")
            else:
                key(run, EXPORT)
        wait(run, lambda s: not visible(s) and TITLE not in s[0] and "failed" in s[-1].lower())
        require(
            "UNEXPECTED" not in str(rows(run)) and not (root / ".state").exists(), "guest effect"
        )
        command(run, "ProjectSearch")
        # Invalid registrations fail before the picker opens. Once the
        # picker has suspended, an invalid callback retires the owner.
        error = (
            "Plugin command failed" if name in ("duplicate", "lower") else "Unknown plugin command"
        )
        wait(run, lambda s: error in s[-1] and not visible(s))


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
