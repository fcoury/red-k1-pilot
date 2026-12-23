"""Real preferences, visibility, restart and matching probes for Alt-R."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_literal import WORK, host, verify, fixed, require, environment
from reference_literal import (
    example,
    opened,
    TOGGLE,
    DOT,
    TARGET,
    SOURCE,
    GRANT,
    filters,
    saved,
    record,
    red,
    compare,
    PROFILES,
    frame,
    status,
    badge,
    visible,
    press,
    command,
    key,
    capture,
    rows,
    wait,
    history,
    picker_history,
)
from reference_find import PLUGIN, launch, start, end
from live_literal import expect, view, close, begin, intact, raw

INVALID = {
    "hidden": dict(filters(False), hidden=True),
    "ignored": dict(filters(False), ignored=True),
    "follow": dict(filters(True), follow=True),
    "extra": dict(filters(True), other=True),
    "partial": {"regex": False},
    "bad-type": dict(filters(True), regex=1),
    "bad-follow": dict(filters(True), follow=0),
    "string": "false",
    "array": [],
    "number": 42,
}
PAGES = ["page-regex", "page-literal", "page-wide", "page-repeat"]
COMMON = [
    "newline",
    "brackets",
    "braces",
    "quote",
    "empty-class",
    "case-fold",
    "backslash",
    "repeat-mode",
    *PAGES,
]
SPECIAL = "restart owner preserve history private null budget missing linked ignored-file hidden-file binary directory-link oversize paste change-before-first old-no-state".split()
RECOVERY = [
    "identity-preview",
    "identity-open",
    "identity-split",
    "identity-history",
    "readonly",
    "readonly-query",
    "bom",
]
ALL = [*COMMON, *INVALID, *SPECIAL, *RECOVERY]


def common(exe, vm, name):
    if name in PAGES:
        c = example(name, body="foo.bar\n" * 14)
        with opened(exe, c, vm) as (root, run):
            begin(run)
            press(run, DOT)
            capture(run, DOT)
            if name == "page-wide":
                run("resize-window", "-t", "pilot", "-x", "100", "-y", "20")
                wait(run, lambda s: len(s) == 20 and visible(s))
                time.sleep(0.14)
            if name != "page-regex":
                key(run, TOGGLE)
                wait(run, lambda s: badge(s) and status(s) == "14 matches")
            if name == "page-repeat":
                key(run, TOGGLE)
                wait(run, lambda s: not badge(s) and status(s) == "14 matches")
            run("send-keys", "-t", "pilot", "PageDown")
            time.sleep(0.15)
            press(run, "Enter")
            require(
                frame(run, c, 0)["position"] == ("11:1" if name == "page-wide" else "7:1"),
                "incorrect page",
            )
        return
    if name == "newline":
        c = example(name, body=r"pre \n" + "\n")
        with opened(exe, c, vm) as (root, run):
            begin(run)
            press(run, r"\n")
            wait(
                run,
                lambda s: ("Invalid regex" in str(s) if vm else "not allowed in a regex" in str(s)),
            )
            key(run, TOGGLE)
            v = capture(run, r"\n")
            require(
                badge(rows(run)) and v["selected"][0][1] == "lib/:1:5", "literal newline escape"
            )
            press(run, "Enter")
            final = frame(run, c, 0)
            require(
                final["position"] == "1:5" and saved(root, vm) == filters(False), "literal location"
            )
        return
    query = {
        "brackets": "[x]",
        "braces": "f{2}",
        "quote": 'a"b',
        "empty-class": "[]",
        "case-fold": "é.t",
        "backslash": r"\w+",
        "repeat-mode": DOT,
    }[name]
    body = "pre " + query + "\n"
    steps = [TOGGLE, query]
    if name == "repeat-mode":
        steps += [TOGGLE, TOGGLE]
    c = example(name, *steps, body=body, accept="Enter")
    r = record(exe, c, vm)
    require(
        r["final"]["position"] == "1:5"
        and r["final"]["file"] == "blue.txt"
        and r["views"][-1]["literal"]
        and r["stored"] == filters(False)
        and r["after"] == [[query], [query]],
        "wrong literal opening",
    )


def restart(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "project_search.lua").write_bytes(PLUGIN.read_bytes())
        (root / "file.txt").write_text("ab.cd\nabXcd\n")
        (root / ".ignore").write_text("red/\n*.lua\n")
        for i in range(3):
            args = [
                "--plugin-host",
                str(vm),
                "--plugin",
                "project_search.lua",
                "--plugin-state",
                ".state",
                "--grant-project-search",
                GRANT,
                "--grant-project-toggle",
                GRANT,
                "file.txt",
            ]
            with launch(exe, root, args) as run:
                start(run)
                wait(run, lambda s: "Loaded project_search" in s[-1])
                begin(run)
                press(run, "ab.cd")
                literal = i == 1
                expect(run, "ab.cd", "1 matches" if literal else "2 matches", literal)
                key(run, TOGGLE)
                expect(run, "ab.cd", "2 matches" if literal else "1 matches", not literal)
                close(run)
                end(run)
            require(saved(root, vm) == filters(literal), "mode lost across restart")
            require((root / ".state").stat().st_mode & 0o077 == 0, "non-private mode file")


def flags(exe, vm):
    search = ["--grant-project-search", GRANT]
    grant = ["--grant-project-toggle", GRANT]
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        for bad in [
            grant,
            search + grant + grant,
            search + grant[:-1],
            search + grant[:-1] + ["project_search/Other"],
            search + grant[:-1] + ["other/ProjectSearch"],
            search + grant[:-1] + ["bad"],
        ]:
            result = subprocess.run(
                [exe, "--plugin-host", vm, "--plugin", "project_search.lua", *bad],
                cwd=d,
                env=environment(Path(d)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=6,
            )
            require(
                result.returncode != 0 and b"project" in result.stderr.lower(), str(result.stderr)
            )


def recovery(exe, vm, name):
    marker = "guarded98765"

    def setup(root, script, args):
        path = root / ".state"
        data = json.loads(path.read_bytes())
        data["owners"]["other"] = {"private": marker}
        path.write_text(json.dumps(data))

    c = example(name, both=name == "identity-split")
    if name == "bom":
        c["files"][TARGET] = "\ufeffyfoo.bar\n"
    with opened(exe, c, vm, navigate=name != "identity-preview", modify=setup) as (root, run):
        path = root / ".state"
        old = path.read_bytes()
        begin(run)
        if name == "bom":
            press(run, DOT)
            capture(run, DOT)
            key(run, TOGGLE)
            expect(run, DOT, "1 matches", True)
            before = path.read_bytes()
            press(run, "Enter")
            intact(root, run, before)
            require("Cannot open result" in rows(run)[-1], "unsafe BOM column")
            return
        if name.startswith("identity"):
            moved = root / "moved_state.txt"
            path.rename(moved)
            path.write_bytes(old)
            path.chmod(0o600)
            require(path.stat().st_ino != moved.stat().st_ino, "same inode")
            press(run, marker)
            expect(run, marker, "0 matches", False)
            if name == "identity-history":
                raw(run, b"\x7f" * len(marker) + DOT.encode())
                view(run, False)
                press(run, "Enter")
            else:
                key(run, TOGGLE)
            intact(root, run, old)
            require(
                "changed" in rows(run)[-1].lower() and moved.read_bytes() == old, "exclusion lost"
            )
            begin(run)
            press(run, marker)
            expect(run, marker, "0 matches", False)
            close(run)
            moved.replace(path)
        else:
            if name == "readonly-query":
                press(run, DOT)
                view(run, False)
            path.chmod(0o400)
            key(run, TOGGLE)
            intact(root, run, old)
            require("permission denied" in rows(run)[-1].lower(), "missing failure")
            path.chmod(0o600)
        begin(run)
        press(run, DOT)
        view(run, False)
        key(run, TOGGLE)
        view(run, True)
        close(run)
        require(saved(root, vm) == filters(False), "retry failed")
        require(not history(root, vm) and not picker_history(root, vm), "unexpected history")


def exercise(exe, vm, name):
    if name in RECOVERY:
        return recovery(exe, vm, name)
    if name in COMMON:
        return common(exe, vm, name)
    if name == "restart":
        return restart(exe, vm)
    if name == "missing":
        return flags(exe, vm)
    c = example(name, entries=["older", DOT])
    if name == "ignored-file":
        c["files"][".ignore"] += "excluded.txt\n"
    with tempfile.TemporaryDirectory(dir=WORK) as other:
        outer = Path(other)

        def setup(root, script, args):
            if name in ("linked", "directory-link"):
                outside = outer / "secret.txt"
                outside.write_text("foo.bar\n")
                if name == "linked":
                    (root / "linked.txt").symlink_to(outside)
                else:
                    (root / "external").symlink_to(outer, target_is_directory=True)
            if name == "ignored-file":
                (root / "excluded.txt").write_text("foo.bar\n")
            if name == "hidden-file":
                (root / ".hidden").write_text("foo.bar\n")
            if name == "binary":
                (root / "binary.txt").write_bytes(b"foo.bar\0")
            if name == "oversize":
                (root / "large.txt").write_bytes(b"foo.bar\n" + b"x" * 524288)
            path = root / ".state"
            if not path.exists():
                return
            data = json.loads(path.read_bytes())
            owners = data["owners"]
            owner = owners["project_search"]
            if name in INVALID:
                owner["filters"] = INVALID[name]
            if name == "null":
                owner["filters"] = None
            if name in ("owner", "preserve"):
                owner["note"] = "untouched"
                owners["other"] = {"filters": filters(False), "note": "mine"}
            if name == "budget":
                owner["pad"] = ""
                owner["pad"] = "x" * (
                    524280 - len(json.dumps(data, separators=(",", ":")).encode())
                )
            path.write_text(json.dumps(data, separators=(",", ":")))

        with opened(exe, c, vm, modify=setup, persist=name != "old-no-state") as (root, run):
            path = root / ".state"
            if name in INVALID:
                before = path.read_bytes()
                command(run, "ProjectSearch")
                wait(
                    run,
                    lambda s: any(
                        n in s[-1].lower() for n in ("failed", "invalid", "unavailable", "denied")
                    ),
                )
                intact(root, run, before)
                return
            begin(run)
            if name == "paste":
                raw(run, b"\x1b[200~foo.bar\nother\x1b[201~")
            else:
                press(run, DOT)
            if name != "change-before-first":
                view(run, False)
            before = path.read_bytes() if path.exists() else None
            key(run, TOGGLE)
            if name == "budget":
                intact(root, run, before)
                require(rows(run)[-1].strip(), "silent store failure")
                return
            view(run, True)
            if name in ("history", "preserve"):
                press(run, "Enter")
                require(frame(run, c, 0)["file"] == "blue.txt", "missing open")
                require(
                    history(root, vm) == [DOT] and picker_history(root, vm) == ["older", DOT],
                    "history changed",
                )
            else:
                close(run)
                if name == "old-no-state":
                    require(not path.exists(), "unexpected persisted file")
                    return
                require(
                    picker_history(root, vm) == ["older", DOT] and not history(root, vm),
                    "unexpected history",
                )
            require(saved(root, vm) == filters(False), "lost flag")
            if name in ("preserve", "owner"):
                owners = json.loads(path.read_bytes())["owners"]
                require(
                    owners["other"] == {"filters": filters(False), "note": "mine"}
                    and owners["project_search"]["note"] == "untouched",
                    "lost unrelated preferences",
                )
            if name == "private":
                require(path.stat().st_mode & 0o077 == 0, "public state")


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
