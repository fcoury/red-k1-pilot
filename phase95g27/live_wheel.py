"""Exercise wheel routing, failed activation, identity and input recovery in native terminals."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_wheel import WORK, host, require, verify, fixed
from reference_wheel import (
    case,
    click,
    pair,
    wheel,
    packet,
    press,
    opened,
    observe,
    begin,
    export,
    reveal,
    rows,
    wait,
    visible,
    key,
    send,
    command,
    history,
    picker_history,
    TITLE,
    TARGET,
    SOURCE,
    DOT,
    EXPORT,
    F4,
    TOGGLE,
)
from live_activate import (
    BAD,
    STALE,
    DELAYED,
    change,
    storage,
    relay,
    requests,
    source,
    success,
    dismiss,
    close,
    raw,
)

HELD = "escape ctrl-c quit-row duplicate resize timeout typeahead delayed held-click held-paste partial".split()
INVALID = {
    "horizontal-left": b"\x1b[<66;61;3M",
    "horizontal-right": b"\x1b[<67;61;3M",
    "motion": b"\x1b[<97;61;3M",
    "motion-up": b"\x1b[<96;61;3M",
    "extra-button": b"\x1b[<129;61;3M",
    "extra-bits": b"\x1b[<193;61;3M",
    "zero-x": b"\x1b[<65;0;3M",
    "zero-y": b"\x1b[<65;61;0M",
    "large-x": b"\x1b[<65;121;3M",
    "large-y": b"\x1b[<65;61;25M",
    "huge": b"\x1b[<65;" + b"9" * 100 + b";3M",
    "no-button": b"\x1b[<;61;3M",
    "missing": b"\x1b[<65;3M",
    "extra": b"\x1b[<65;61;3;1M",
    "status": b"\x1b[<65;61;23M",
    "command": b"\x1b[<65;61;24M",
    "gap": b"\x1b[<65;56;3M",
    "source": b"\x1b[<65;9;3M",
    "bad-final": b"\x1b[<65;61;3J",
    "negative": b"\x1b[<65;-1;3M",
}
CONTROL = """single split-bytes partial-resize partial-small tiny picker overlay no-panel
read-only picker-open light inactive dirty-source dirty-target stale-buffer focus same-file
old-id re-export reloaded unloaded persisted after-close no-storage dense inactive-narrow
twice page-wheel wheel-page zero saturated no-move-click same-id changed-id reverse
same-then-wheel dirty-undo modal-click held-owner""".split()
ALL = BAD + STALE + DELAYED + HELD + list(INVALID) + CONTROL


def snapshot(root, run, first, mark, light=False, width=120):
    time.sleep(0.14)
    view = observe(root, run, width, light)
    require(
        view["selected"] == mark and f":{first}:" in view["rows"][0],
        f"visible {view['rows'][0]}, selected {view['selected']}, expected {first}, {mark}",
    )
    return view


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


def exercise(exe, vm, name):
    dirty = name in ("dirty-source", "dirty-undo")
    allow = name not in ("read-only", "picker-open")
    c = case(
        name,
        count=500 if name == "dense" else 44,
        dirty=dirty,
        light=name == "light",
        lines={"zero": 0, "saturated": 9223372036854775807, "dense": 500}.get(name),
    )
    c["navigate"] = name != "read-only"
    mode = "hold" if name in HELD + DELAYED else name
    if name.endswith("other-line"):
        c["files"][TARGET] += "end\n"
    if name == "same-file":
        c["files"][SOURCE] = c["files"].pop(TARGET)
    if name == "old-id":
        c["after"] = ["x"]
    if name == "re-export":
        c["after"] = [EXPORT]
    if name == "persisted":
        c["plugin"] = ["remembered"]
        c["entries"] = ["picker"]

    def setup(root, script, args):
        if name in ("private", "persisted"):
            p, data = storage(root, c, True)
            p.write_text(json.dumps(data))
            p.chmod(0o600)
        relay(root, args, vm, mode)

    with tempfile.TemporaryDirectory(dir=WORK) as outer, opened(
        exe, c, vm, allow=allow, modify=setup, persist=name != "no-storage"
    ) as (root, run):
        state = root / ".state"
        before = state.read_bytes() if state.exists() else None
        release = root / ".release"

        def unchanged():
            require(
                (state.read_bytes() if state.exists() else None) == before, "preferences changed"
            )
            require(not requests(root, "event"), "worker received wheel event")

        def finish():
            close(run)
            unchanged()

        def inert():
            snapshot(root, run, 1, 1)
            source(run)
            require(not requests(root), "unwanted activation")
            finish()

        if name == "stale-buffer":
            command(run, "e " + TARGET)
            wait(run, lambda s: "blue.txt" in s[-2])
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2])
            c["files"][TARGET] += "another\n"
            (root / TARGET).write_text(c["files"][TARGET])
        if name == "no-panel":
            key(run, "resize-120-24")
            press(run, 120, wheel(repeat=3))
            time.sleep(0.16)
            source(run)
            unchanged()
            return
        if name in ("picker", "overlay", "modal-click"):
            begin(run, c)
            if name != "picker":
                export(run)
            press(run, 120, [wheel(), *pair(2)] if name == "modal-click" else wheel(repeat=2))
            time.sleep(0.18)
            require(visible(rows(run)) and not requests(root), "clicked through picker")
            if name == "picker":
                export(run)
            dismiss(run)
            inert()
            return
        reveal(run, c)
        if name in INVALID:
            raw(run, INVALID[name] * 2)
            inert()
            return
        if name in ("unloaded", "reloaded", "after-close"):
            if name == "after-close":
                close(run)
            else:
                dismiss(run)
                command(
                    run,
                    ("plugin-unload" if name == "unloaded" else "plugin-reload")
                    + " project_search",
                )
                wait(run, lambda s: TITLE not in s[0])
            press(run, 120, wheel())
            time.sleep(0.15)
            source(run)
            unchanged()
            return
        if name in ("partial-resize", "partial-small", "tiny", "inactive-narrow"):
            if name.startswith("partial"):
                raw(run, b"\x1b[<65;61;")
                time.sleep(0.10)
            if name == "inactive-narrow":
                dismiss(run)
            w = 100 if name == "partial-resize" else 60 if name == "inactive-narrow" else 40
            key(run, f"resize-{w}-14")
            time.sleep(0.15)
            if name in ("tiny", "inactive-narrow"):
                press(run, w, wheel())
                time.sleep(0.10)
            key(run, "resize-120-24")
            time.sleep(0.14)
            if name.startswith("partial"):
                raw(run, b"3M")
            if name == "inactive-narrow":
                key(run, "C-w w")
            inert()
            return
        if name in ("same-id", "changed-id", "no-move-click"):
            step = wheel(False) if name == "no-move-click" else wheel()
            press(run, 120, [click(9), step, click(6 if name == "same-id" else 9)])
            if name == "changed-id":
                snapshot(root, run, 4, 9)
                source(run)
                require(not requests(root), "same cell retargeted")
            else:
                success(run, "9:5")
            finish()
            return
        if name in ("inactive", "held-owner"):
            dismiss(run)
        if name == "page-wheel":
            key(run, "PageDown")
            time.sleep(0.14)
        if name == "split-bytes":
            b = packet(120, wheel())
            raw(run, b[:6])
            time.sleep(0.09)
            raw(run, b[6:])
        elif name == "same-then-wheel":
            press(run, 120, [click(12), wheel()])
        elif name == "reverse":
            press(run, 120, [wheel(repeat=2), wheel(False)])
        else:
            press(run, 120, wheel(repeat=2 if name == "twice" else 1))
        if name == "wheel-page":
            key(run, "PageDown")
        first = {
            "page-wheel": 23,
            "wheel-page": 23,
            "dense": 480,
            "saturated": 24,
            "twice": 7,
            "zero": 1,
        }.get(name, 4)
        marked = {"same-then-wheel": 9, "reverse": 7, "zero": 1}.get(name, 4)
        snapshot(root, run, first, marked, c["light"])
        require(not requests(root), "wheel opened a file")
        if name in ("single", "zero", "read-only", "picker-open", "inactive"):
            if not allow:
                key(run, "Enter")
                press(run, 120, pair(2))
                time.sleep(0.16)
            if name == "inactive":
                key(run, "j")
                wait(run, lambda s: "2:1" in s[-2])
                key(run, "C-w w")
                time.sleep(0.13)
            else:
                source(run)
            require(not requests(root), "opened without grant")
            finish()
            return
        if name in STALE + DELAYED:
            kind = name.removeprefix("late-")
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
                unchanged()
            return
        if name == "held-owner":
            press(run, 120, pair(4))
        else:
            key(run, "Enter")
        if name in BAD:
            wait(run, lambda s: TITLE not in s[0])
            source(run)
            unchanged()
            require(len(requests(root)) == 1, "forged request count")
            return
        if name in HELD:
            wait(run, lambda s: (root / ".waiting").exists())
            press(run, 120, wheel(repeat=2))
            if name == "timeout":
                wait(run, lambda s: TITLE not in s[0])
                release.touch()
                source(run)
                unchanged()
                return
            if name == "resize":
                key(run, "resize-130-29")
            elif name == "held-click":
                press(run, 120, pair(5))
            elif name != "delayed":
                raw(
                    run,
                    {
                        "escape": b"\x1b",
                        "ctrl-c": b"\x03",
                        "quit-row": b"q",
                        "duplicate": b"\r\r",
                        "typeahead": b"jiDRAFT",
                        "partial": b"\x1b[<65;61;",
                        "held-paste": b"\x1b[200~iDRAFT\x1b[201~",
                    }[name],
                )
            time.sleep(0.14)
            source(run)
            release.touch()
            if name in ("escape", "ctrl-c", "quit-row"):
                time.sleep(0.23)
                source(run)
                unchanged()
                if name == "quit-row":
                    wait(run, lambda s: TITLE not in s[0])
                else:
                    dismiss(run)
                return
        if name == "old-id":
            time.sleep(0.24)
            source(run)
            finish()
            return
        if name == "stale-buffer":
            wait(run, lambda s: "Cannot open result" in s[-1])
            source(run)
            finish()
            return
        index = first + marked - 1
        pos = f"{index}:{6 if name=='dense' else 5}"
        success(run, pos, "ink.txt" if name == "same-file" else "blue.txt")
        if name == "partial":
            raw(run, b"3M")
        if name in HELD:
            snapshot(root, run, 4, 4, width=130 if name == "resize" else 120)
        calls = requests(root)
        require(len(calls) == 1 and calls[0]["index"] == index, "wrong target")
        if name == "dirty-target":
            dismiss(run)
            send(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
            press(run, 120, wheel())
            time.sleep(0.13)
            press(run, 120, pair(4))
            wait(run, lambda s: "Cannot open result" in s[-1])
            require("[+]" in rows(run)[-2], "dirty target changed")
        if name == "focus":
            key(run, "j")
            snapshot(root, run, 4, 5)
            press(run, 120, wheel())
            time.sleep(0.12)
            press(run, 120, pair(5))
            success(run, "11:5")
        finish()
        if name == "persisted":
            require(
                history(root, vm) == c["plugin"] and picker_history(root, vm) == c["entries"],
                "lost history",
            )
        if dirty:
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2] and "[+]" in s[-2])
            if name == "dirty-undo":
                key(run, "u")
                wait(run, lambda s: "[+]" not in s[-2])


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
        print(m, len(results[m]), "wheel and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
