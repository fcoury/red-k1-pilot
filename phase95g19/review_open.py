"""Retain the reader findings, direct offset controls and history ownership cases."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_open import WORK, host, fixed, verify, require
from reference_open import (
    red,
    PROFILES,
    opened,
    choose,
    observe,
    command,
    send,
    keys,
    rows,
    wait,
    capture,
    history,
    visible,
    status,
)
from cases_open import journey, WORD, TARGET

BREAKS = {"cr": "\r", "vt": "\v", "ff": "\f", "nel": "\x85", "ls": "\u2028", "ps": "\u2029"}
COMMON = [
    *BREAKS,
    "crlf",
    "crlf-cr",
    "full-scalar",
    "combining",
    "cycle",
    "dirty",
    "split",
    "vsplit",
    "trim",
]
K1 = [
    "mid-scalar",
    "state-conflict",
    "state-owner",
    "state-bound",
    "stale-retry",
    "late-config",
    "old-config",
    "guest-history",
    "float-column",
    "float-line",
    "other-key",
    "wrong-head",
]


def check(exe, vm, name):
    try:
        return run_case(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc


def run_case(exe, vm, name):
    c = journey(name)
    if name == "cycle":
        # The Rust fixture keeps preferences and command logs below its
        # disposable root. Do not search those copies of previous queries.
        c["files"][".ignore"] = "red/\n*.lua\n"
    if name in BREAKS:
        c = journey(name, body="foo" + BREAKS[name] + WORD + "\n")
    elif name in ("crlf", "crlf-cr"):
        c = journey(name, body="abc\r\n", query="$" if name == "crlf" else r"\r$")
        c["files"][".ignore"] = "red\nsrc\n*.lua\n"
    elif name in ("mid-scalar", "full-scalar"):
        c = journey(
            name,
            body="hello ßorchid39\n",
            query=r"(?-u:\x9f)orchid39" if name == "mid-scalar" else r"(?-u:\xc3\x9f)orchid39",
        )
    elif name == "combining":
        c = journey(name, body="hello e\u0301orchid39\n", query=r"\x{301}orchid39")
    elif name == "trim":
        c = journey(name, body="hello   orchid39  done\n", query="  orchid39  ")
    elif name in ("old-config", "late-config"):
        c = journey(name, body="wrap=false\n# orchid39\n")

    def modify(root, script, args):
        if name in ("old-config", "late-config"):
            conf = root / "settings.toml"
            args.extend(["--config", str(conf)])
            if name == "old-config":
                conf.symlink_to(root / TARGET)
            else:
                conf.write_text("wrap=false\n")
        if name in ("state-owner", "state-bound", "guest-history"):
            data = {
                "red_plugin_state": 1,
                "owners": {
                    "other": {"note": "keep"},
                    "project_search": {
                        "history_by_cwd": {
                            "/else": ["preserved"],
                            str(root): (
                                ["a", WORD, "b"]
                                if name != "state-bound"
                                else [str(i) for i in range(108)]
                            ),
                        }
                    },
                },
            }
            (root / ".state").write_text(json.dumps(data))
            (root / ".state").chmod(0o600)
        if name in ("guest-history", "wrong-head", "other-key"):
            before = 'red.storage.set("history_by_cwd", history_by_cwd)'
            prefix = {
                "guest-history": 'history_by_cwd["/else"]={"injected"}',
                "wrong-head": 'history_by_cwd[red.state.cwd][1]="injected"',
                "other-key": 'red.storage.set("other", {"injected"})',
            }[name]
            script.write_text(script.read_text().replace(before, prefix + "\n    " + before))
        if name.startswith("float-"):
            k = name.split("-")[1]
            before = 'red.editor.open_location(util.get(item, "data", "location"), target)'
            script.write_text(
                script.read_text().replace(
                    before,
                    f'local loc=util.get(item, "data", "location")\n    loc.{k}=loc.{k}+0.0\n    red.editor.open_location(loc,target)',
                )
            )

    with opened(exe, c, vm, modify=modify) as (root, run):
        if name in ("split", "vsplit"):
            command(run, name)
            wait(run, lambda s: "[2/2]" in s[-2])
            send(run, "2j")
            wait(run, lambda s: "3:1" in s[-2])
        if name == "dirty":
            send(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
        query = c["queries"][0]
        command(run, "ProjectSearch")
        capture(run, "")
        send(run, query)
        wait(run, lambda s: status(s) == "1 matches")
        if name == "state-conflict":
            (root / ".state").write_text("external bytes")
        if name == "late-config":
            (root / "settings.toml").unlink()
            (root / "settings.toml").symlink_to(root / TARGET)
        if name == "stale-retry":
            (root / TARGET).write_text(c["files"][TARGET] + "addition\n")
        keys(run, ["Enter"])
        wait(run, lambda s: not visible(s))
        time.sleep(0.13)
        s = rows(run)
        if name in (
            "mid-scalar",
            "state-conflict",
            "stale-retry",
            "old-config",
            "late-config",
            "other-key",
            "wrong-head",
            "float-column",
            "float-line",
        ):
            require(
                "ink.txt" in s[-2] and "1:1" in s[-2] and s[-1].strip(),
                f"accepted or silent {s[-2:]}",
            )
            if name == "state-conflict":
                require((root / ".state").read_text() == "external bytes", "overwrote state")
                (root / ".state").unlink()
            require(not history(root, vm), "history changed on rejection")
            if name == "stale-retry":
                (root / TARGET).write_text(c["files"][TARGET])
            if name in ("mid-scalar", "stale-retry", "state-conflict"):
                choose(run, journey(name))
                keys(run, ["Enter"])
                wait(run, lambda s: not visible(s) and "blue.txt" in s[-2])
                require(history(root, vm) == [WORD], "retry failed")
            return name
        require("blue.txt" in s[-2] and "[+]" not in s[-2], f"target {s[-2:]}")
        pos = (
            "1:4"
            if name in BREAKS or name.startswith("crlf")
            else {"full-scalar": "1:7", "combining": "1:8", "trim": "1:7"}.get(name, "2:4")
        )
        require(" " + pos in s[-2], f"position {s[-2]}")
        if name in ("state-owner", "guest-history", "state-bound"):
            owners = json.loads((root / ".state").read_text())["owners"]
            require(
                owners["other"] == {"note": "keep"}
                and owners["project_search"]["history_by_cwd"]["/else"] == ["preserved"],
                "history isolation",
            )
            wanted = [WORD] + ([str(i) for i in range(99)] if name == "state-bound" else ["a", "b"])
            require(history(root, vm) == wanted, "history order")
        else:
            require(history(root, vm) == [query.strip()], "wrong query")
        if name == "dirty":
            command(run, "bp")
            s = wait(run, lambda s: "ink.txt" in s[-2] and "[+]" in s[-2])
            require("Draft" in s[0], "lost unsaved text")
            send(run, "u")
            wait(run, lambda s: "Draft" not in s[0] and "[+]" not in s[-2])
        if name in ("split", "vsplit"):
            require("[2/2]" in s[-2], "wrong pane")
            run("send-keys", "-t", "pilot", "C-w", "w")
            wait(run, lambda s: "ink.txt" in s[-2] and "1:1 [1/2]" in s[-2])
        if name == "cycle":
            for q in ("amber", WORD, "Cobalt", WORD):
                choose(run, journey(name, query=q))
                keys(run, ["Enter"])
                file = "blue.txt" if q == WORD else "ink.txt"
                wait(run, lambda s: not visible(s) and file in s[-2])
                require(history(root, vm)[0] == q, "history order")
            require(history(root, vm) == [WORD, "Cobalt", "amber"], "failed deduplication")
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for m in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (red(m[5:]), None) if m.startswith("rust-") else (host.program(m), host.worker(m))
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[m] = list(
                pool.map(lambda name: check(exe, vm, name), COMMON + (K1 if vm else []))
            )
        print(m, len(results[m]), "review cases passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
