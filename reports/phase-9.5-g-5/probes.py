"""Repeat the extra CLI, isolation and jump timing checks after verify_v.py."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "phase95g5"))
from live_v import WORK, expect, host, launch, start, wait, end, prepare, send, verify
from reference_v import PLUGIN, red, stable, PROFILES, fixed
from regressions_v import more
from terminal import environment


def check_grants():
    result = {}
    for mode in host.MODES:
        exe = host.program(mode)
        with tempfile.TemporaryDirectory(dir=WORK) as directory:
            p = Path(directory)
            args = ["--plugin-host", str(host.worker(mode)), "--grant-viewport", "indent_guides"]
            plugin = ["--plugin", str(PLUGIN)]
            probes = [
                (args, "requires an explicit --plugin"),
                (args + plugin + plugin, "Ambiguous viewport grant"),
                (args + plugin + args[2:], "Duplicate viewport grant"),
                (args[2:] + plugin, "requires --plugin-host"),
                (args + ["--plugin-dir", str(PLUGIN.parent)], "requires an explicit --plugin"),
                (args[:-1] + ["../indent_guides"], "requires OWNER"),
                (args[:-1], "requires OWNER"),
            ]
            result[mode] = []
            for params, message in probes:
                trial = subprocess.run(
                    [exe, *params],
                    env=environment(p),
                    cwd=p,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    timeout=4,
                )
                msg = (trial.stderr + trial.stdout).decode().strip()
                assert trial.returncode and message in msg, (msg, message)
                result[mode].append(msg)
        print(mode, len(probes), "grant parsing checks passed")
    (WORK / "cli-grants.json").write_text(json.dumps(result, indent=2) + "\n")


def check_agent():
    data = {}
    for mode in host.MODES:
        with tempfile.TemporaryDirectory(dir=WORK) as td:
            p = Path(td)
            owner = p / "reader.lua"
            (p / "editor.txt").write_text("example\n")
            owner.write_text("""local red = require("red")
    local observed = false
    red.on("editor:ready",function(ctx)
      observed = ctx.snapshot.viewport().rows[1].text == "example"
    end)
    red.command{name="Visible",run=function(ctx) ctx.ui.message(tostring(observed)) end}
    red.command{name="State",agent=true,result="boolean",run=function(ctx)return observed end}
    red.command{name="Access",agent=true,result="integer",run=function(ctx)
      local v=ctx.snapshot.viewport()
      return v and 1 or 0
    end}""")
            flags = [
                "--plugin-host",
                str(host.worker(mode)),
                "--grant-viewport",
                "reader",
                "--grant",
                "reader/Access",
                "--grant",
                "reader/State",
                "--plugin",
                "reader.lua",
                "editor.txt",
            ]
            with launch(host.program(mode), p, flags) as run:
                start(run)
                wait(run, lambda s: "Loaded reader" in s[-1])
                expect(run, "Visible", "true")
                expect(run, "agent reader/State", "Result: false")
                expect(run, "agent reader/Access", "Read-only violation")
                expect(run, "Visible", "true")
                end(run)
                data[mode] = [
                    "ready observed text",
                    "agent isolated state",
                    "viewport denied",
                    "owner retained state",
                ]
            print(mode, "isolated viewport from agent")
    (WORK / "agent-grants.json").write_text(json.dumps(data, indent=2) + "\n")


def check_jumps():
    c = next(x for x in more() if x["name"] == "wrapped-jump")
    evidence = {}
    for mode, exe, worker in [("rust-" + m, red(m), None) for m in PROFILES] + [
        ("k1-" + m, host.program(m), host.worker(m)) for m in ["release", "debug"]
    ]:
        elapsed = []
        for _ in range(3):
            with tempfile.TemporaryDirectory(dir=WORK) as d:
                root = Path(d)
                cfg, args = prepare(root, c, worker)
                with launch(exe, root, [*args, *c["files"]], settings=cfg) as run:
                    start(run)
                    if worker:
                        wait(run, lambda s: "Loaded indent_guides" in s[-1])
                    assert stable(run, c["files"])["position"] == "1:1"
                    before = time.monotonic_ns()
                    send(run, "50j")
                    wait(run, lambda s: s[-2].rstrip().endswith(" 51:1"))
                    elapsed.append(round((time.monotonic_ns() - before) / 1e6, 2))
                    for action, pos in [("130l", "51:131"), ("2k", "49:131")]:
                        send(run, action)
                        wait(run, lambda s: s[-2].rstrip().endswith(" " + pos))
                    end(run)
        evidence[mode] = elapsed
        print(mode, "50j observed in ms", elapsed)
    (WORK / "jump-timing.json").write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    check_grants()
    check_agent()
    check_jumps()
    verify(info)
    fixed()
