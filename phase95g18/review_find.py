"""Independent review cases. Inspect real result rows even when labels clip."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import re
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_find import WORK, host, fixed, verify, require
from reference_find import (
    red,
    PROFILES,
    command,
    keys,
    rows,
    wait,
    capture,
    dismiss,
    send,
    replace,
    opened,
    visible,
    status,
)
from cases_find import case

FILTERS = {
    "nested": {"lib/.ignore": "a.txt\n", "lib/a.txt": "violet77\n"},
    "git-nested": {".git/config": "", "lib/.gitignore": "a.txt\n", "lib/a.txt": "violet77\n"},
    "exclude": {".git/info/exclude": "a.txt\n", "a.txt": "violet77\n"},
    "globstar": {".ignore": "lib/**/a.txt\n", "lib/sub/deep/a.txt": "violet77\n"},
    "globstar-zero": {".ignore": "lib/**/a.txt\n", "lib/a.txt": "violet77\n"},
    "sibling": {"sub/.ignore": "other.txt\n", "sub/other.txt": "violet77\n"},
    "relative": {"sub/.rgignore": "/a.txt\n", "sub/a.txt": "violet77\n"},
}
PATTERNS = {
    "empty": ("^$", ["2:1"]),
    "hex": (r"\x41mber", ["3:1"]),
    "class": (r"\S+mber", ["1:1", "3:1", "4:1"]),
    "newline": (r"\n", []),
}
CASES = [*FILTERS, *PATTERNS, "name", "path", "dirty", "cancel", "clear", "arrow", "regex-recovery"]
EXTRA = ["private-move", "private-replace", "private-create", "private-update"]


def private(exe, vm, name):
    def config(root, dest, args):
        state = root / "state.json"
        if name != "private-create":
            state.write_text(
                json.dumps(dict(red_plugin_state=1, owners=dict(other=dict(note="melon77"))))
            )
            state.chmod(0o600)
        args.extend(["--plugin-state", "state.json"])
        if name in ("private-create", "private-update"):
            # A different local owner writes a new inode through the real storage API.
            (root / "scribe.lua").write_text(
                'local r=require("red")\nr.command{name="PutNote",run=function() '
                'r.storage.set("note","melon".."77") r.ui.message("stored") end}\n'
            )
            args[2:2] = ["--plugin", "scribe.lua"]

    with opened(exe, case(name), vm, modify=config) as (root, run):
        if name in ("private-create", "private-update"):
            command(run, "PutNote")
            wait(run, lambda s: "stored" in s[-1])
        state = root / "state.json"
        require("melon77" in state.read_text(), "missing stored canary")
        for moved in (False, True):
            if moved:
                state.rename(root / "public.txt")
                if name == "private-replace":
                    state.write_text('{"red_plugin_state":1,"owners":{}}')
                    state.chmod(0o600)
            command(run, "ProjectSearch")
            capture(run, "")
            send(run, "melon77")
            require(capture(run, "melon77")["status"] == "0 matches", "private state exposed")
            dismiss(run)


def review(exe, vm, name):
    if name in EXTRA:
        private(exe, vm, name)
        return name
    files = {".ignore": "red\n*.lua\n"}
    if name in FILTERS:
        files.update({"lib/other.txt": "violet77\n", **FILTERS[name]})
    if name == "name":
        files["a" * 70 + ".txt"] = "violet77\n"
    if name == "path":
        files["d" * 68 + "/leaf.txt"] = "violet77\n"
    with opened(exe, case(name, files=files, text="amber kite\n\nAmber leaf\nAMBER\n"), vm) as (
        root,
        run,
    ):
        if name == "dirty":
            send(run, "ichange88<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        command(run, "ProjectSearch")
        capture(run, "")
        if name in PATTERNS:
            query, locations = PATTERNS[name]
            send(run, query)
            if name == "newline":
                wait(
                    run,
                    lambda s: any("not allowed" in line or "Invalid regex" in line for line in s),
                )
                replace(run, query, "Amber")
                require(capture(run, "Amber")["status"] == "1 matches", "failed recovery")
            else:
                s = wait(run, lambda s: status(s) == f"{len(locations)} matches")
                actual = re.findall(r"ink\.txt\s+src/:(\d+:\d+)", "\n".join(s))
                require(actual == locations, f"{name} positions {actual}")
        elif name in FILTERS:
            send(run, "violet77")
            result = capture(run, "violet77")
            require(
                result["status"] == "1 matches"
                and result["items"] == [["other.txt", "lib/:1:1", "violet77"]],
                f"{name} {result}",
            )
        elif name in ("name", "path"):
            send(run, "violet77")
            s = wait(run, lambda s: status(s) == "1 matches")
            require(any(re.search(r"›.+\S.+violet77", r) for r in s), "long name hid match")
        elif name == "dirty":
            send(run, "change88")
            require(capture(run, "change88")["status"] == "0 matches", "read unsaved buffer")
            require(dismiss(run)["dirty"], "lost edit")
            send(run, "u")
            wait(run, lambda s: "[+]" not in s[-2] and "change88" not in s[0])
            return name
        elif name == "cancel":
            send(run, "amb")
            keys(run, ["C-c"])
            wait(run, lambda s: not visible(s))
            time.sleep(0.2)
            command(run, "ProjectSearch")
            capture(run, "")
        elif name == "arrow":
            send(run, "amber")
            capture(run, "amber")
            keys(run, ["Down"])
            wait(run, lambda s: any("›" in r and "src/:3:1" in r for r in s))
        else:
            old = "[" if name == "regex-recovery" else "amber"
            send(run, old)
            capture(run, old)
            replace(run, old, "")
            require(not capture(run, "")["items"], "stale rows")
        require(not dismiss(run)["dirty"], "unexpected change")
    return name


def check(exe, vm, name):
    try:
        return review(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(
                pool.map(lambda n: check(exe, vm, n), CASES + (EXTRA if vm else []))
            )
        print(mode, len(results[mode]), "review cases passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
