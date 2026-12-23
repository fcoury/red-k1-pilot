"""Exercise confirmed differences with the real picker, worker and stdio transport."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_refs import (
    WORK,
    COMMAND,
    PROFILES,
    PLUGIN,
    red,
    launch,
    ready,
    install,
    request,
    command,
    opened,
    respond,
    progress,
    showing,
    stable,
    keys,
    send,
    wait,
    rows,
    end,
)
from cases_refs import FILES, case, location, base
from verify_refs import host, require, fixed, verify, record
from terminal import environment

CASES = ["rank", "smart-case", "alt-p", "f4", "timeout", "tokens", "burst"]
PAIR = case("pair", base()[:2])


def at_target(run):
    wait(run, lambda s: not showing(s) and "sample.rs" in s[-2] and s[-2].endswith(" 6:4"))


def selection(exe, worker, name):
    if name == "rank":
        path = "sub/other.rs"
        c = case(
            "dot",
            [location(5), location(1, 3, path)],
            query=".",
            files={"sample.rs": FILES["sample.rs"], path: FILES["other.rs"]},
        )
        result = record(exe, c, worker)
        require(result["position"] == "6:4" and result["file"] == "sample.rs", "root filename lost")
        require("sample.rs:6:4" in result["frames"][-1]["items"][0], "wrong first row")
        return
    with opened(exe, PAIR, worker) as (root, run):
        command(run, COMMAND)
        request(root, run)
        respond(root, result=PAIR["result"])
        require(stable(run, PAIR)["preview"], "missing preview")
        if name == "smart-case":
            send(run, "OTHER.RS:2:4")
            wait(
                run,
                lambda s: showing(s)
                and "OTHER.RS:2:4" in str(s)
                and not any(".rs:" in r and "│" in r for r in s),
            )
            keys(run, ["Enter"])
            time.sleep(0.14)
            require(showing(rows(run)), "selected a non-matching target")
            keys(run, ["Escape"])
            wait(run, lambda s: not showing(s) and s[-2].endswith(" 1:1"))
            return

        def visible(s):
            return any("fn alpha()" in r.split("│", 1)[-1] for r in s if "│" in r)

        key = "M-p" if name == "alt-p" else "F4"
        run("send-keys", "-t", "pilot", key)
        wait(
            run,
            lambda s: showing(s)
            and not visible(s)
            and any("›" in r and "sample.rs:6:4" in r for r in s),
        )
        run("send-keys", "-t", "pilot", key)
        wait(run, lambda s: showing(s) and visible(s))
        keys(run, ["Enter"])
        at_target(run)


def timing(exe, worker, name):
    with opened(exe, PAIR, worker) as (root, run):
        if name == "tokens":
            progress(root, run, 0, (7, "begin"), ("7", "begin"))
            command(run, COMMAND)
            wait(run, lambda s: showing(s) and any("Waiting for" in r for r in s))
            progress(root, run, 1, (7, "end"))
            request(root, run)
            respond(root, result=[location(5)])
        else:
            command(run, COMMAND)
            first = request(root, run)
            progress(root, run, 0, ("scan", "begin"))
            respond(root, error=dict(code=-32803, message="index timed out"))
            wait(run, lambda s: showing(s) and any("Waiting for" in r for r in s))
            progress(root, run, 1, ("scan", "end"))
            second = request(root, run, 1)
            require(
                first["params"] == second["params"] and first["id"] != second["id"], "bad retry"
            )
            respond(root, 1, result=[location(5)])
        at_target(run)


def burst(exe, worker, overflow=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        settings, _, args = install(root, PAIR, worker)
        source = (PLUGIN.parent / "fidget.lua").read_bytes()
        if worker:
            (root / "fidget.lua").write_bytes(source)
            args = ["--plugin", "fidget.lua", "--grant-progress", "fidget", *args]
        else:
            (root / "red/plugins/spinner.lua").write_bytes(source)
            settings += '\nspinner="spinner.lua"'
        with launch(
            exe,
            root,
            args + list(FILES),
            settings=settings,
            server=None if worker else root / "fixture",
        ) as run:
            ready(root, run, worker)
            command(run, COMMAND)
            request(root, run)
            times = 190 if overflow else 32
            pairs = [(i, kind) for i in range(times) for kind in ("begin", "end")]
            progress(root, run, 0, ("index", "begin"), *pairs, ("index", "end"))
            respond(root, result=[location(5)])
            if overflow:
                wait(
                    run, lambda s: not showing(s) and any("queue full" in row.lower() for row in s)
                )
                require(rows(run)[-2].endswith(" 1:1"), "navigated after overflow")
            else:
                at_target(run)
            end(run)


def conflict(exe, worker):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        _, _, args = install(root, PAIR, worker)
        res = subprocess.run(
            [exe, *args, "--grant-progress", "lsp_symbols"],
            cwd=root,
            env=environment(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
        )
        require(
            res.returncode != 0
            and b"Progress and references require different owners" in res.stderr + res.stdout,
            "grant conflict",
        )


def check(exe, worker, name):
    try:
        if name == "burst":
            burst(exe, worker)
        elif name == "overflow":
            burst(exe, worker, True)
        elif name == "conflict":
            conflict(exe, worker)
        elif name in ("tokens", "timeout"):
            timing(exe, worker, name)
        else:
            selection(exe, worker, name)
    except Exception as exc:
        raise RuntimeError(name) from exc
    return name


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, worker = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        names = CASES + ["conflict", "overflow"] if worker else CASES
        with ThreadPoolExecutor(max_workers=2) as pool:
            results[mode] = list(pool.map(lambda n: check(exe, worker, n), names))
        print(mode, results[mode], flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
