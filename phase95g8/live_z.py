"""Exercise streaming input, malformed updates and retirement with real workers."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import runpy
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_z import (
    ROOT,
    HERE,
    WORK,
    fixed,
    opened,
    show,
    settled,
    status,
    outline,
    showing,
    wait,
    rows,
    send,
    keys,
    command,
    respond,
    start,
    end,
    launch,
)
from verify_z import host, require, verify
from verify_g import expect, dismissed
from cases_y import case, symbol

INVALID = [
    "wrong-id",
    "wrong-call",
    "handle",
    "method",
    "offset",
    "timer",
    "next",
    "early-end",
    "late-end",
    "status",
    "count",
    "control",
    "uri",
    "coordinate",
    "key",
    "label",
    "detail",
    "parent",
    "icon",
    "extra",
    "duplicate",
    "oversized",
    "die",
    "timeout",
]
CONTROL = ["first", "filter", "cancel", "empty-cancel", "accept", "hold-row", "resize", "restart"]
OTHER = [
    "unload",
    "reload",
    "late",
    "replace",
    "limit",
    "preview",
    "oversized-batch",
    "invalid-last",
]
ALL = [*INVALID, *CONTROL, *OTHER, "orphan", "orphan-small"]


def proxy(root, worker, scenario, index=2):
    path = root / "peer"
    path.write_text(f"#!{sys.executable} -ISBu\n" + (HERE / "proxy_z.py").read_text())
    path.chmod(0o700)
    (root / "control").write_text(
        json.dumps(dict(worker=str(worker), scenario=scenario, index=index))
    )
    return path


def position(screen, pos):
    return not showing(screen) and screen[-2].rstrip().endswith(" " + pos)


def check_trace(root):
    trace = list(map(json.loads, (root / "trace").read_bytes().splitlines()))
    require(
        trace
        == [
            [0, 64, "Loading 64/129 symbols"],
            [64, 64, "Loading 128/129 symbols"],
            [128, 1, "129 symbols"],
        ],
        f"unexpected batches {trace}",
    )


def fresh(root, run, index):
    respond(root, index, result=[symbol("safe", 1, 3)])
    command(run, "LspDocumentSymbols")
    wait(run, lambda s: showing(s) and any("safe" in r and "╴" in r for r in s))
    keys(run, ["Enter"])
    wait(run, lambda s: position(s, "2:4"))


def controlled(exe, worker, name):
    c = outline(name, 64 if name == "orphan-small" else 129)
    at = 1 if name in ("first", "empty-cancel") else 3 if name == "late-end" else 2
    if name == "hold-row":
        # A later exact match outranks the selected, already visible prefix.
        c["symbols"][1]["name"] = "alpha_long"
        c["symbols"][75]["name"] = "alpha"
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        gate = Path(tmp)
        peer = proxy(gate, worker, "wait" if name in CONTROL else name, at)
        with opened(exe, c, peer) as (root, run):
            respond(root, result=c["symbols"])
            command(run, "LspDocumentSymbols")
            if name.startswith("orphan"):
                settled(run, "")
                keys(run, ["Down", "Enter"])
                wait(
                    run,
                    lambda s: (gate / "target").exists()
                    and not showing(s)
                    and "failed" in s[-1].lower(),
                )
                time.sleep(0.15)
                require(position(rows(run), "1:1"), "orphan moved cursor")
                return
            if name in INVALID:
                wait(
                    run,
                    lambda s: not showing(s) and ("failed" in s[-1].lower() or "Failed:" in s[-1]),
                )
                require(
                    position(rows(run), "1:1") and not (gate / "target").exists(),
                    "invalid batch moved",
                )
                return
            # The worker can reach the gate between a terminal capture
            # and the filesystem probe. Wait for both sides to agree.
            screen = wait(
                run,
                lambda s: (gate / "waiting").exists()
                and showing(s)
                and status(s) == f"Loading {(at-1)*64}/129 symbols",
            )
            if name in ("cancel", "empty-cancel", "restart"):
                keys(run, ["Escape"])
            elif name == "accept":
                keys(run, ["Down", "Down"])
                wait(run, lambda s: any("›" in r and "item0002" in r for r in s))
                keys(run, ["Enter"])
            elif name == "hold-row":
                send(run, "alpha")
                wait(run, lambda s: any("›" in r and "alpha_long" in r for r in s))
            else:
                if name == "resize":
                    run("resize-window", "-t", "pilot", "-x", "68", "-y", "18")
                    wait(run, lambda s: len(s) == 18)
                send(run, "item0128")
                wait(run, lambda s: any("item0128" in r and "╴" not in r for r in s))
            time.sleep(0.11)
            (gate / "release").touch()
            if name in ("cancel", "empty-cancel", "restart"):
                dismissed(run)
                require(
                    position(rows(run), "1:1") and not (gate / "target").exists(), "cancel moved"
                )
                if name == "restart":
                    respond(root, 1, result=c["symbols"])
                    command(run, "LspDocumentSymbols")
                    wait(run, showing)
                    settled(run, "")
                    keys(run, ["Enter"])
                    wait(run, lambda s: position(s, "1:4"))
                else:
                    fresh(root, run, 1)
            elif name == "accept":
                wait(run, lambda s: position(s, "3:4"))
                require(
                    json.loads((gate / "target").read_text())["location"]["line"] == 2,
                    "remapped selection",
                )
            elif name == "hold-row":
                wait(
                    run,
                    lambda s: status(s) == "129 symbols"
                    and any("›" in r and "alpha_long" in r for r in s),
                )
                keys(run, ["Enter"])
                wait(run, lambda s: position(s, "2:4"))
                check_trace(gate)
            else:
                settled(run, "item0128")
                keys(run, ["Enter"])
                wait(run, lambda s: position(s, "129:4"))
                check_trace(gate)


def other(exe, worker, name):
    c = case("too-many") if name == "limit" else outline(name, 129)
    with opened(exe, c, worker) as (root, run):
        if name in ("oversized-batch", "invalid-last"):
            if name == "oversized-batch":
                for i in range(64, 128):
                    c["symbols"][i]["name"] = "x" * 3500
            else:
                c["symbols"][-1]["name"] = "\x1b[H"
            respond(root, result=c["symbols"])
            command(run, "LspDocumentSymbols")
            wait(run, lambda s: "Document symbols unavailable" in s[-1])
            fresh(root, run, 1)
        elif name in ("unload", "late", "replace"):
            command(run, "LspDocumentSymbols")
            wait(run, lambda s: (root / "request-0").exists())
            if name == "unload":
                expect(run, "plugin-unload lsp_symbols", "Unloaded lsp_symbols")
            elif name == "replace":
                expect(run, "plugin-reload lsp_symbols", "Loaded lsp_symbols")
            else:
                send(run, "iZ<Esc>")
                wait(run, lambda s: "[+]" in s[-2])
            respond(root, result=c["symbols"])
            wait(run, lambda s: (root / "sent-0").exists())
            time.sleep(0.18)
            require(not showing(rows(run)), "stale picker")
            if name == "replace":
                fresh(root, run, 1)
        elif name == "limit":
            # Repeat G.7's frozen too-many input with its new positive outcome.
            respond(root, result=[symbol(str(i), 5, 3) for i in range(65)])
            command(run, "LspDocumentSymbols")
            wait(run, lambda s: status(s) == "65 symbols")
            send(run, "64")
            wait(run, lambda s: any("›" in r and "64" in r and "╴" in r for r in s))
            keys(run, ["Enter"])
            wait(run, lambda s: position(s, "6:4"))
        else:
            show(root, run, c)
            settled(run, "")
            keys(run, ["Escape"])
            dismissed(run)
            expect(run, "plugin-reload lsp_symbols", "Loaded lsp_symbols")
            fresh(root, run, 1)


def preview(exe, worker):
    demo = runpy.run_path(str(ROOT / "examples/outline/preview.py"))
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        demo["prepare"](root)
        before = (root / "sample.rs").read_bytes()
        with launch(exe, root, demo["command"](root, exe, worker)[1:]) as run:
            start(run)
            wait(run, lambda s: "Loaded lsp_symbols" in s[-1])
            command(run, "LspDocumentSymbols")
            wait(run, showing)
            send(run, "step_1023")
            settled(run, "step_1023")
            keys(run, ["Enter"])
            wait(run, lambda s: position(s, "1029:4"))
            end(run)
        require((root / "sample.rs").read_bytes() == before, "demo wrote file")


def check(exe, vm, name):
    if name == "preview":
        preview(exe, vm)
    elif name in OTHER:
        other(exe, vm, name)
    else:
        controlled(exe, vm, name)
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results[mode] = list(
                pool.map(lambda n: check(host.program(mode), host.worker(mode), n), ALL)
            )
        print(mode, len(ALL), "native batch and lifetime probes passed", flush=True)
    verify(info)
    (WORK / "live.json").write_text(json.dumps(results, indent=2) + "\n")
