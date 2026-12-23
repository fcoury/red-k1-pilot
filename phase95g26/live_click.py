"""Exercise real pointer input, deferred navigation and stale targets in temporary projects."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_click import WORK, host, require, verify, fixed
from reference_click import (
    case,
    click,
    pair,
    report,
    tap,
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

HELD = "escape ctrl-c quit-row duplicate resize timeout typeahead delayed held-click held-paste".split()
INVALID = {
    "release": b"\x1b[<0;61;3m",
    "wheel-up": b"\x1b[<64;61;3M",
    "wheel-down": b"\x1b[<65;61;3M",
    "hover": b"\x1b[<35;61;3M",
    "drag": b"\x1b[<32;61;3M",
    "right": b"\x1b[<2;61;3M",
    "middle": b"\x1b[<1;61;3M",
    "zero-x": b"\x1b[<0;0;3M",
    "zero-y": b"\x1b[<0;61;0M",
    "large-x": b"\x1b[<0;121;3M",
    "large-y": b"\x1b[<0;61;25M",
    "huge": b"\x1b[<0;" + b"9" * 100 + b";3M",
    "no-button": b"\x1b[<;61;3M",
    "missing": b"\x1b[<0;3M",
    "extra": b"\x1b[<0;61;3;1M",
    "status": b"\x1b[<0;61;23M",
    "command": b"\x1b[<0;61;24M",
    "gap": b"\x1b[<0;56;3M",
    "source": b"\x1b[<0;9;3M",
}
CONTROL = """single-slow split-bytes partial-resize partial-small tiny picker overlay no-panel
read-only picker-open release-break expired third fourth blank first-column trailing-column
light inactive dirty-source dirty-target stale-buffer focus same-file old-id re-export
ignored-meta reloaded unloaded persisted after-close no-storage dense no-replay""".split()
ALL = BAD + STALE + DELAYED + HELD + list(INVALID) + CONTROL


def selected(root, run, n, w=120, light=False):
    time.sleep(0.13)
    view = observe(root, run, w, light)
    require(view["selected"] == n, f"marked {view['selected']} wanted {n}")


def check(exe, vm, name):
    try:
        exercise(exe, vm, name)
    except Exception as exc:
        raise RuntimeError(f"{name}: {exc}") from exc
    return name


def exercise(exe, vm, name):
    dirty = name == "dirty-source"
    allow = name not in ("read-only", "picker-open")
    c = case(name, count=500 if name == "dense" else 6, dirty=dirty, light=name == "light")
    c["navigate"] = name != "read-only"
    mode = "hold" if name in HELD + DELAYED else name
    if name.endswith("other-line"):
        c["files"][TARGET] += "end\n"
    if name == "same-file":
        c["files"][SOURCE] = c["files"].pop(TARGET)
    if name == "old-id":
        c["after"] = ["x"]
    if name == "re-export":
        c["after"] = ["x", EXPORT]
        c["files"][TARGET] = "v01 foo.bar\nv02 foo.barx\n"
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
            require(not requests(root, "event"), "guest received pointer event")

        def inert(n=1):
            selected(root, run, n)
            source(run)
            require(not requests(root), "unexpected opening")

        def finish():
            close(run)
            unchanged()

        if name == "stale-buffer":
            command(run, "e " + TARGET)
            wait(run, lambda s: "blue.txt" in s[-2])
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2])
            c["files"][TARGET] += "updated\n"
            (root / TARGET).write_text(c["files"][TARGET])
        if name == "no-panel":
            key(run, "resize-120-24")
            press(run, 120, pair(2))
            time.sleep(0.17)
            source(run)
            unchanged()
            require(not requests(root), "activation without panel")
            return
        if name in ("picker", "overlay"):
            begin(run, c)
            if name == "overlay":
                export(run)
            press(run, 120, pair(3))
            time.sleep(0.16)
            require(visible(rows(run)) and not requests(root), "clicked through picker")
            if name == "picker":
                export(run)
            dismiss(run)
            inert()
            finish()
            return
        reveal(run, c)
        if name in INVALID:
            raw(run, INVALID[name] * 2)
            inert()
            finish()
            return
        if name in ("read-only", "picker-open", "ignored-meta", "blank"):
            events = pair(3)
            if name == "ignored-meta":
                events = [click(3), click(0), click(3)]
            if name == "blank":
                events = [click(3), click(11), click(3)]
            press(run, 120, events)
            inert(3)
            finish()
            return
        if name in ("single-slow", "expired"):
            press(run, 120, click(2))
            inert(2)
            time.sleep(0.45)
            press(run, 120, click(2))
            inert(2)
            if name == "single-slow":
                finish()
                return
            press(run, 120, click(2))
        elif name == "split-bytes":
            packet = tap(120, click(2))
            raw(run, packet[:6])
            time.sleep(0.08)
            raw(run, packet[6:] + packet)
        elif name in ("partial-resize", "partial-small"):
            raw(run, b"\x1b[<0;61;")
            time.sleep(0.08)
            key(run, "resize-40-8" if name == "partial-small" else "resize-104-22")
            time.sleep(0.11)
            key(run, "resize-120-24")
            time.sleep(0.13)
            raw(run, b"3M" + tap(120, click(2)))
            inert(2)
            finish()
            return
        elif name == "tiny":
            key(run, "resize-40-8")
            wait(run, lambda s: "Resize" in str(s))
            press(run, 120, pair(3))
            time.sleep(0.1)
            key(run, "resize-120-24")
            wait(run, lambda s: TITLE in s[0])
            inert()
            finish()
            return
        elif name in ("unloaded", "reloaded", "after-close"):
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
            press(run, 120, pair(2))
            time.sleep(0.15)
            source(run)
            unchanged()
            require(not requests(root), "retired panel opened")
            return
        elif name in STALE + DELAYED:
            kind = name.removeprefix("late-")
            if name in DELAYED:
                press(run, 120, pair(2))
                wait(run, lambda s: (root / ".waiting").exists())
            with change(root, Path(outer), kind):
                if name in DELAYED:
                    release.touch()
                else:
                    press(run, 120, pair(2))
                wait(run, lambda s: "Cannot open result" in s[-1])
                source(run)
                require(len(requests(root)) == 1 and TITLE in rows(run)[0], "lost stale panel")
            if kind == "ignore":
                (root / ".ignore").write_text(c["files"][".ignore"])
            close(run)
            if kind != "private":
                unchanged()
            return
        else:
            if name in ("inactive", "focus"):
                dismiss(run)
            if name == "dense":
                key(run, "G")
                wait(run, lambda s: "blue.txt:500:6:" in str(s))
            events = {
                "third": pair(2) + [click(2)],
                "fourth": pair(2) * 2,
                "release-break": pair(2, 1, 64),
                "first-column": pair(2, 1),
                "trailing-column": pair(2, 64),
                "re-export": pair(1),
                "dense": pair(21),
            }.get(name, pair(2))
            press(run, 120, events)
        if name in BAD:
            wait(run, lambda s: TITLE not in s[0])
            source(run)
            unchanged()
            require(len(requests(root)) == 1, "forged request count")
            return
        if name in HELD:
            wait(run, lambda s: (root / ".waiting").exists())
            if name == "timeout":
                wait(run, lambda s: TITLE not in s[0])
                release.touch()
                source(run)
                unchanged()
                return
            if name == "resize":
                key(run, "resize-130-29")
            elif name == "held-click":
                press(run, 120, pair(4))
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
            time.sleep(0.11)
            source(run)
            release.touch()
            if name in ("escape", "ctrl-c", "quit-row"):
                time.sleep(0.22)
                source(run)
                unchanged()
                if name == "quit-row":
                    wait(run, lambda s: TITLE not in s[0])
                else:
                    dismiss(run)
                return
        if name == "old-id":
            time.sleep(0.2)
            source(run)
            finish()
            return
        if name == "stale-buffer":
            wait(run, lambda s: "Cannot open result" in s[-1])
            source(run)
            finish()
            return
        success(
            run,
            "500:6" if name == "dense" else "2:5",
            "ink.txt" if name == "same-file" else "blue.txt",
        )
        time.sleep(0.16)
        require(len(requests(root)) == 1, "duplicate opening")
        if name == "dirty-target":
            dismiss(run)
            send(run, "iDraft<Esc>")
            wait(run, lambda s: "[+]" in s[-2])
            press(run, 120, pair(4))
            wait(run, lambda s: "Cannot open result" in s[-1])
            require("[+]" in rows(run)[-2], "target changed")
        if name == "focus":
            key(run, "j")
            selected(root, run, 3)
            press(run, 120, pair(4))
            success(run, "4:5")
        if name == "no-replay":
            press(run, 120, click(2))
            time.sleep(0.17)
            require(len(requests(root)) == 1, "triple click reused a pair")
        finish()
        if name == "persisted":
            require(
                history(root, vm) == c["plugin"] and picker_history(root, vm) == c["entries"],
                "lost history",
            )
        if dirty:
            command(run, "bp")
            wait(run, lambda s: "ink.txt" in s[-2] and "[+]" in s[-2])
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
        print(m, len(results[m]), "mouse and isolation checks passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
