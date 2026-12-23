"""Observe the editor, wire, file scope and cancellation of real project queries."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_find import WORK, host, ROOT, fixed, verify, require, environment
from cases_find import case, SOURCE
from reference_find import (
    GRANT,
    opened,
    keys,
    send,
    wait,
    rows,
    visible,
    command,
    replace,
    capture,
    dismiss,
    status,
)

BAD = (
    [
        f"{stage}-{name}"
        for stage in ["query", "timer", "first", "result"]
        for name in ["id", "call", "handle", "seq", "extra", "method", "effects", "crash"]
    ]
    + [
        "query-status",
        "query-timer",
        "query-delay",
        "query-query",
        "timer-query",
        "timer-key",
        "timer-literal",
        "timer-preview",
    ]
    + [
        f"{stage}-{name}"
        for stage in ["first", "result"]
        for name in ["status", "count", "row", "key"]
    ]
)
HOLD = [
    f"{s}-{k}"
    for s in ("query", "timer", "first", "result")
    for k in ("cancel", "replace", "resize")
] + ["result-timeout"]
LIFE = [
    "first",
    "burst",
    "before-timer",
    "clear",
    "repeat",
    "cancel",
    "reload",
    "arrows",
    "read-only",
    "hidden",
    "ignored",
    "ignore-file",
    "git-ignore",
    "link",
    "directory-link",
    "hardlink",
    "binary",
    "invalid-text",
    "oversize",
    "excluded-root",
    "ordered",
    "row-limit",
    "span-limit",
    "large",
    "utf8",
    "saved",
    "boundaries",
    "reopen",
    "right-command",
    "wrong-command",
    "ordinary",
    "no-grant",
]
ALL = BAD + HOLD + LIFE


def trace(root):
    return [json.loads(line) for line in (root / ".trace").read_text().splitlines() if line]


def events(root, kind):
    found = []
    for when, req in trace(root):
        value = req.get("response", {}).get("value")
        if isinstance(value, dict) and value.get("kind") == kind:
            found.append((when, value))
    return found


def start_search(run):
    command(run, "ProjectSearch")
    wait(run, lambda s: visible(s) and status(s) == "Type to search")


def setup(root, dest, args, vm, name, outer):
    relay = root / ".relay"
    relay.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_find.py").read_text()
    )
    relay.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(worker=str(vm), name=name)))
    args[1] = str(relay)
    if name == "ordinary":
        args.extend(["--grant-files", GRANT])
    if name == "excluded-root":
        args.extend(["--root", "src"])
        # Only the configured root is eligible, even for an adjacent file.
        (root / "outside.txt").write_text("violet900\n")
    target = root / "excluded.txt"
    blocked = outer / "blocked.txt"
    blocked.write_text("violet900 protected\n")
    if name == "link":
        target.symlink_to(blocked)
    if name == "directory-link":
        target.symlink_to(outer, target_is_directory=True)
    if name == "hardlink":
        os.link(blocked, target)
    if name == "binary":
        target.write_bytes(b"violet900\x00data\n")
    if name == "invalid-text":
        target.write_bytes(b"violet900\xffdata\n")
    if name == "oversize":
        target.write_bytes(b"violet900\n" + b"a" * 524288)
    if name == "hidden":
        (root / ".hidden").write_bytes(blocked.read_bytes())
    if name in ("ignored", "ignore-file", "git-ignore"):
        rule = {"ignored": ".rgignore", "ignore-file": ".ignore", "git-ignore": ".gitignore"}[name]
        (root / rule).write_text("excluded.txt\n")
        target.write_bytes(blocked.read_bytes())


def lifecycle(root, run, name):
    start_search(run)
    if name in BAD or name in HOLD:
        send(run, "amber")
        if name in HOLD:
            wait(run, lambda s: (root / ".waiting").exists())
            action = name.split("-")[1]
            if action == "cancel":
                keys(run, ["Escape"])
            if action == "replace":
                replace(run, "amber", "star")
                wait(run, lambda s: any("star" in r and "│" in r for r in s))
            if action == "resize":
                run("resize-window", "-t", "pilot", "-x", "90", "-y", "31")
            if action != "timeout":
                time.sleep(0.12)
                (root / ".continue").touch()
                if action == "cancel":
                    wait(run, lambda s: not visible(s) and "NORMAL" in s[-2])
                    start_search(run)
                    dismiss(run)
                    return
                query = "star" if action == "replace" else "amber"
                result = capture(run, query)
                require(
                    result["items"][0][2]
                    == ("red cobalt star" if action == "replace" else "amber kite"),
                    "stale rows",
                )
                dismiss(run)
                return
        s = wait(run, lambda s: not visible(s) and "failed" in s[-1].lower(), seconds=8)
        require("FORGED" not in str(s) and "[+]" not in s[-2], "forged data")
        return
    if name in ("burst", "before-timer"):
        send(run, "amb")
        if name == "before-timer":
            keys(run, ["Escape"])
            wait(run, lambda s: not visible(s))
            time.sleep(0.18)
            require(not events(root, "timer"), "late timer")
            return
        send(run, "er")
        require(capture(run, "amber")["status"] == "1 matches", "burst")
        require(len(events(root, "timer")) == 1, "unnecessary searches")
    elif name in ("first", "right-command"):
        send(run, "cobalt")
        result = capture(run, "cobalt")
        require(result["status"] == "3 matches", "search count")
        first = events(root, "first")
        done = events(root, "result")
        require(len(first) == len(done) == 1 and first[0][0] < done[0][0], "missing first")
        require(first[0][1]["item"] == done[0][1]["result"]["items"][0], "first row changed")
        require(first[0][1]["request_id"] == done[0][1]["request_id"] == 1, "wrong request")
        require(
            events(root, "timer")[0][1]["seq"] == events(root, "query")[-1][1]["seq"], "wrong timer"
        )
    elif name in ("cancel", "clear", "reopen", "reload", "read-only", "arrows", "repeat"):
        for i in range(5 if name == "repeat" else 1):
            send(run, "cobalt")
            require(capture(run, "cobalt")["status"] == "3 matches", "bad count")
            if name == "arrows":
                keys(run, ["Down"])
                wait(run, lambda s: any("src/:3:5" in r and "›" in r for r in s))
            if name == "read-only":
                keys(run, ["Enter"])
                time.sleep(0.12)
                require(visible(rows(run)), "selected a path")
            if name in ("repeat", "clear"):
                replace(run, "cobalt", "")
                require(not capture(run, "")["items"], "retained matches")
        if name == "cancel":
            keys(run, ["C-c"])
            wait(run, lambda s: not visible(s))
            return
        if name in ("reopen", "reload"):
            dismiss(run)
            if name == "reload":
                command(run, "plugin-reload project_search")
                wait(run, lambda s: "Loaded project_search" in s[-1])
            start_search(run)
            require(not capture(run, "")["items"], "items on reopen")
    elif name in ("row-limit", "span-limit", "large", "ordered", "utf8", "boundaries", "saved"):
        word = "violet900"
        if name == "saved":
            (root / SOURCE).write_text("violet900 disk\n")
        send(run, word)
        total = {
            "row-limit": "500 matches (limit reached)",
            "span-limit": "1 matches (limit reached)",
            "large": "1 matches",
            "ordered": "3 matches",
            "utf8": "1 matches",
            "boundaries": "2 matches",
            "saved": "1 matches",
        }[name]
        s = wait(run, lambda s: status(s) == total, seconds=10)
        entries = events(root, "result")[-1][1]["result"]["items"]
        require(len(entries) == int(total.split()[0]), "wrong length")
        if name == "ordered":
            require(
                [item["label"] for item in entries] == ["a.txt", "ink.txt", "z.txt"], "wrong order"
            )
        if name == "utf8":
            hit = entries[0]
            require(
                hit["detail_matches"] == [[4, 13]] and hit["data"]["location"]["column"] == 9,
                "column units",
            )
        if name == "saved":
            require("violet900 disk" in str(s), "did not search saved bytes")
    else:
        send(run, "violet900")
        require(capture(run, "violet900")["status"] == "0 matches", "file escaped scope")
        require(not events(root, "first"), "leaked first row")
    dismiss(run)


def check(exe, vm, name):
    body = {
        "row-limit": "violet900\n" * 501,
        "span-limit": "violet900 " * 257 + "\n",
        "large": "x" * 131072 + "violet900\n",
        "ordered": "violet900 middle\n",
        "utf8": "画 🌙 violet900\n",
        "boundaries": "x" * 16382 + "\nviolet900\nviolet900\n",
    }.get(name)
    files = {"a.txt": "violet900 a\n", "z.txt": "violet900 z\n"} if name == "ordered" else {}
    c = case(name, files=files, **({"text": body} if body else {}))
    grant = None if name in ("ordinary", "no-grant") else GRANT
    if name == "wrong-command":
        grant = "project_search/Other"
    try:
        with tempfile.TemporaryDirectory(dir=WORK) as folder:

            def configure(root, dest, args):
                setup(root, dest, args, vm, name, Path(folder))

            with opened(exe, c, vm, grant=grant, modify=configure) as (root, run):
                if name == "saved":
                    try:
                        lifecycle(root, run, name)
                    finally:
                        (root / SOURCE).write_text(c["files"][SOURCE])
                elif name in ("ordinary", "no-grant"):
                    wait(run, lambda s: "Plugin load failed" in s[-1])
                    require("project_search" not in trace(root)[0][1], "grant leaked")
                elif name == "wrong-command":
                    command(run, "ProjectSearch")
                    wait(run, lambda s: "failed" in s[-1].lower() or "denied" in s[-1].lower())
                    require(not visible(rows(run)) and not events(root, "timer"), "command scope")
                else:
                    lifecycle(root, run, name)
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
    result = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            result[mode] = list(
                pool.map(lambda n: check(host.program(mode), host.worker(mode), n), ALL)
            )
        print(mode, len(result[mode]), "live search checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(result, indent=2) + "\n")
