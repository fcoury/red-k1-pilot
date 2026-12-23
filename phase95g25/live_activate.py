"""Test activation grants, owner loss, stale targets and delayed callbacks in real terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_activate import WORK, host, require, verify, fixed
from reference_activate import (
    case,
    opened,
    begin,
    export,
    reveal,
    rows,
    wait,
    visible,
    key,
    send,
    command,
    observe,
    capture,
    history,
    picker_history,
    saved,
    TITLE,
    TARGET,
    SOURCE,
    DOT,
    EXPORT,
    F4,
    TOGGLE,
)
from reference_recall import storage
from live_open import STALE, DELAYED, change
from live_recall import raw

BAD = [
    "bad-" + k
    for k in "id handle turn index row line column encoding path float fraction negative bool nested effect missing direction extra foreign inner none crash orphan".split()
]
HELD = "escape ctrl-c quit-row duplicate resize timeout typeahead delayed held-paste".split()
CONTROL = (
    """read-only read-split blank miss error inactive no-state history focus repeated dense marked
insert paste split-keys query-back preview toggle again again-miss canceled-search
replace same-row reload unload injected narrow old-after-new dirty-source undo dirty-target
stale-buffer same-file current-dirty open-twice path-colon status""".split()
)
ALL = BAD + STALE + DELAYED + HELD + CONTROL


def relay(root, args, vm, scenario):
    script = root / ".relay"
    script.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("peer_activate.py").read_text()
    )
    script.chmod(0o700)
    (root / ".control").write_text(json.dumps(dict(worker=str(vm), name=scenario)))
    args[1] = str(script)


def requests(root, op="project_panel_activate"):
    return [
        req
        for _, req in map(json.loads, (root / ".trace").read_text().splitlines())
        if req.get("op") == op
    ]


def dismiss(run):
    key(run, "Escape")
    time.sleep(0.12)


def close(run):
    key(run, "q")
    wait(run, lambda s: TITLE not in s[0])
    time.sleep(0.07)


def source(run, dirty=False):
    s = rows(run)
    require(
        "NORMAL" in s[-2]
        and "ink.txt" in s[-2]
        and ("[+]" in s[-2]) == dirty
        and "/2]" not in s[-2]
        and "outside-marker" not in str(s)
        and "FORGED" not in str(s),
        "source changed",
    )
    if not dirty:
        require("1:1" in s[-2], "cursor moved")


def success(run, pos="2:5", file="blue.txt"):
    wait(run, lambda s: TITLE in s[0] and file in s[-2] and s[-2].strip().endswith(" " + pos))
    s = rows(run)
    require(
        "[+]" not in s[-2] and "/2]" not in s[-2] and "NORMAL" in s[-2] and "FORGED" not in str(s),
        "incorrect destination",
    )


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as e:
        raise RuntimeError(f"{name}: {e}") from e
    return name


def exercise(exe, vm, name):
    mode = "hold" if name in HELD + DELAYED else name
    dirty = name in ("dirty-source", "undo", "current-dirty")
    c = case(
        name,
        count=500 if name == "dense" else 6,
        dirty=dirty,
        grant=name == "toggle",
        both=name in ("read-split", "split-keys"),
        width=48 if name == "narrow" else 120,
    )
    if name in ("blank", "miss", "error"):
        c["query"] = {"blank": "", "miss": "never882", "error": "["}[name]
    if name.endswith("other-line"):
        c["files"][TARGET] += "end\n"
    if name == "marked":
        c["before"] = ["Down", "Down", "Down"]
    if name in ("current-dirty", "same-file"):
        c["files"][SOURCE] = c["files"].pop(TARGET)
    if name == "path-colon":
        c["files"]["lib/sea:sky.txt"] = c["files"].pop(TARGET)
    if name == "replace":
        c["files"][TARGET] = "v01 foo.bar\nv02 foo.barx\n"
    if name == "history":
        c["entries"] = ["previous", "earlier"]
        c["plugin"] = ["remembered"]

    def setup(root, script, args):
        if name in ("private", "history"):
            p, state = storage(root, c, True)
            p.write_text(json.dumps(state))
            p.chmod(0o600)
        relay(root, args, vm, mode)

    with tempfile.TemporaryDirectory(dir=WORK) as outer:
        with opened(
            exe,
            c,
            vm,
            allow=name not in ("read-only", "read-split"),
            modify=setup,
            persist=name != "no-state",
        ) as (root, run):
            state = root / ".state"
            before = state.read_bytes() if state.exists() else None
            release = root / ".release"

            def untouched():
                require(
                    (state.read_bytes() if state.exists() else None) == before,
                    "history or preferences changed",
                )
                require(not requests(root, "event"), "extra guest event")

            if name == "stale-buffer":
                command(run, "e " + TARGET)
                wait(run, lambda s: "blue.txt" in s[-2])
                command(run, "bp")
                wait(run, lambda s: "ink.txt" in s[-2])
                c["files"][TARGET] += "another\n"
                (root / TARGET).write_text(c["files"][TARGET])
            if name in ("preview", "toggle", "query-back", "replace", "same-row"):
                c["after"] = {
                    "preview": [F4],
                    "toggle": [TOGGLE],
                    "query-back": ["x", "BSpace"],
                    "replace": ["x", EXPORT],
                    "same-row": [EXPORT],
                }[name]
            reveal(run, c)
            if name == "toggle":
                require(saved(root, vm)["regex"] is False, "toggle lost")
                before = state.read_bytes()
            if name in (
                "read-only",
                "read-split",
                "blank",
                "miss",
                "error",
                "split-keys",
                "insert",
                "paste",
            ):
                raw(
                    run,
                    {
                        "split-keys": b"\x13\x16",
                        "insert": b"iDRAFT",
                        "paste": b"\x1b[200~iDRAFT\x1b[201~",
                    }.get(name, b"\r"),
                )
                time.sleep(0.17)
                require(not requests(root) and TITLE in rows(run)[0], "unexpected activation")
                close(run)
                source(run)
                untouched()
                return
            if name == "inactive":
                dismiss(run)
                key(run, "Enter")
                time.sleep(0.16)
                require(not requests(root), "opened from editor")
                key(run, "C-w w")
                time.sleep(0.12)
                close(run)
                untouched()
                return
            if name in ("reload", "unload"):
                dismiss(run)
                command(run, "plugin-" + name + " project_search")
                wait(run, lambda s: TITLE not in s[0])
                source(run)
                untouched()
                return
            if name == "injected":
                close(run)
                wait(run, lambda s: "failed" in s[-1].lower())
                source(run)
                untouched()
                return
            if name in ("again", "again-miss", "canceled-search", "old-after-new"):
                dismiss(run)
                if name in ("again-miss", "old-after-new"):
                    c["query"] = "never442"
                if name == "canceled-search":
                    c["query"] = ""
                begin(run, c)
                if name == "old-after-new":
                    export(run)
                dismiss(run)
                if name != "old-after-new":
                    key(run, "C-w w")
                    time.sleep(0.15)
                if name in ("again-miss", "canceled-search", "old-after-new"):
                    key(run, "Enter")
                    time.sleep(0.24)
                    require(
                        TITLE in rows(run)[0]
                        and len(requests(root)) == int(name != "old-after-new"),
                        "obsolete activation",
                    )
                    close(run)
                    source(run)
                    untouched()
                    return
            if name in STALE + DELAYED:
                kind = name.removeprefix("late-")
                key(run, "j")
                if name in DELAYED:
                    key(run, "Enter")
                    wait(run, lambda s: (root / ".waiting").exists())
                with change(root, Path(outer), kind):
                    if name in DELAYED:
                        release.touch()
                    else:
                        key(run, "Enter")
                    wait(run, lambda s: "Cannot open result" in s[-1])
                    source(run)
                    require(len(requests(root)) == 1 and TITLE in rows(run)[0], "lost stale panel")
                if kind == "ignore":
                    (root / ".ignore").write_text(c["files"][".ignore"])
                close(run)
                if kind != "private":
                    untouched()
                return
            key(run, "G" if name == "dense" else "g" if name == "replace" else "j")
            key(run, "Enter")
            if name in BAD:
                wait(run, lambda s: TITLE not in s[0])
                source(run)
                untouched()
                require(len(requests(root)) == 1, "unexpected request count")
                return
            if name in HELD:
                wait(run, lambda s: (root / ".waiting").exists())
                if name == "timeout":
                    wait(run, lambda s: TITLE not in s[0])
                    release.touch()
                    source(run)
                    untouched()
                    return
                if name == "resize":
                    key(run, "resize-133-30")
                elif name != "delayed":
                    raw(
                        run,
                        {
                            "escape": b"\x1b",
                            "ctrl-c": b"\x03",
                            "quit-row": b"q",
                            "duplicate": b"\r\r",
                            "typeahead": b"jiDRAFT",
                            "held-paste": b"\x1b[200~iDRAFT\x1b[201~",
                        }[name],
                    )
                time.sleep(0.12)
                source(run)
                release.touch()
                if name in ("escape", "ctrl-c", "quit-row"):
                    time.sleep(0.23)
                    source(run)
                    untouched()
                    if name == "quit-row":
                        wait(run, lambda s: TITLE not in s[0])
                    else:
                        dismiss(run)
                    return
            if name in ("current-dirty", "stale-buffer"):
                wait(run, lambda s: "Cannot open result" in s[-1])
                close(run)
                source(run, name == "current-dirty")
                untouched()
                return
            target = (
                "ink.txt"
                if name == "same-file"
                else "sea:sky.txt" if name == "path-colon" else "blue.txt"
            )
            success(run, "500:6" if name == "dense" else "2:5", target)
            time.sleep(0.13)
            calls = requests(root)
            require(
                len(calls) == 1
                and calls[0]["index"]
                == (500 if name == "dense" else 1 if name == "replace" else 2),
                "wrong activation",
            )
            require(
                calls[0]["turn"] == (2 if name in ("replace", "same-row") else 1), "wrong export"
            )
            if name in ("open-twice", "repeated", "focus", "status"):
                if name == "focus":
                    dismiss(run)
                    key(run, "C-w w")
                    time.sleep(0.12)
                if name != "open-twice":
                    key(run, "j")
                key(run, "Enter")
                wait(run, lambda s: len(requests(root)) == 2)
                success(run, "2:5" if name == "open-twice" else "3:5")
            if name == "dirty-target":
                dismiss(run)
                send(run, "iDraft<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
                key(run, "C-w w")
                time.sleep(0.13)
                key(run, "j")
                key(run, "Enter")
                wait(run, lambda s: "Cannot open result" in s[-1])
                require("[+]" in rows(run)[-2], "dirty edits lost")
            close(run)
            if name == "history":
                require(
                    history(root, vm) == c["plugin"] and picker_history(root, vm) == c["entries"],
                    "history changed",
                )
            if dirty:
                command(run, "bp")
                wait(run, lambda s: "ink.txt" in s[-2] and "[+]" in s[-2])
                if name == "undo":
                    key(run, "u")
                    wait(run, lambda s: "[+]" not in s[-2])
            untouched()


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
        print(m, len(results[m]), "activation and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
