"""Measure the native PTY after positive handshakes with both script engines."""

import json
from hashlib import sha256
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK


def measure(verified=None, *, listen=False, package=None, provider=None, agent=None):
    # Phase 7's PTY utilities import their own check and terminal modules.
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END
    import tempfile

    if verified is None:
        verified = json.loads((WORK / "verified.json").read_bytes())
    binary = WORK / "release/red-k1"
    worker = WORK / "release/red-k1-plugins"
    editor_hash = sha256(binary.read_bytes()).hexdigest()
    worker_hash = sha256(worker.read_bytes()).hexdigest()
    if (
        editor_hash != verified["builds"]["release"]["sha256"]
        or worker_hash != verified["workers"]["release"]
    ):
        raise ValueError("unverified programs")
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "motion.rs").write_text(
            "".join(f"    let value_{i} = buffer.line({i});\n" for i in range(230))
        )
        source = 'require("red").command{name="First",run=function(ctx) ctx.ui.message("lua-active") end}'
        if listen:
            source += """
local red = require("red")
local count, row, ordered = 0, 0, true
red.on("cursor:moved", function(_, e)
    count = count + 1
    row = row + ((count <= 150 or count > 300) and 1 or -1)
    ordered = ordered and e.y == row and e.x == 0 and e.lsp_character == 0
end)
red.command{name="Observed",run=function(ctx)
    ctx.ui.message("ordered=" .. tostring(ordered) .. " moves=" .. count)
end}
"""
        (root / "one.lua").write_text(source)
        (root / "two.hk").write_text(
            '#[red::command(name="Second")] fn act(){red::execute("Print","husk-active");}'
        )
        args = ["--plugin-host", str(worker)]
        if agent:
            args += ["--agent-provider", str(agent(root))]
        if provider:
            args += ["--grant-process", "delayed/wait=" + str(provider(root))]
        with terminal(binary, root, [*args, "motion.rs"]) as (
            client,
            initial,
        ):
            if b"38;2;229;102;107" not in initial:
                raise ValueError("missing keyword style")
            commands = [
                ("plugin-load one.lua", b"Loaded one"),
                ("plugin-load two.hk", b"Loaded two"),
                ("plugin First", b"lua-active"),
                ("plugin Second", b"husk-active"),
            ]
            if package:
                import shutil

                shutil.copytree(package, root / "visits")
                commands.extend([("plugin-load visits", b"Loaded visits"), ("Visit", b"1 total")])
            if provider:
                commands.extend(
                    [("plugin-load delayed.lua", b"Loaded delayed"), ("Begin", b"job-ready")]
                )
            if agent:
                commands.append(("ask slow", b"Agent: Waiting"))
            for cmd, expected in commands:
                client.finish(":" + cmd + "\r")
                client.through(expected)
                client.through(END)
            samples = []
            line = top = 0
            start = time.perf_counter_ns()
            for i, k in enumerate(b"j" * 150 + b"k" * 150 + b"j" * 20):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                output = client.key(bytes([k]))
                samples.append(time.perf_counter_ns() - before)
                line += 1 if k == 106 else -1
                top = min(max(top, line - 18), max(0, line - 3))
                if (
                    not output.endswith(f"\x1b[{line-top+1};7H".encode() + END)
                    or f" {line+1}:1 ".encode() not in output
                ):
                    raise ValueError(f"missed motion {i+1}")
            elapsed = time.perf_counter_ns() - start
            if listen:
                client.finish(":plugin Observed\r")
                client.through(b"ordered=true moves=320")
                client.through(END)
            if provider:
                (root / "release").touch()
                client.through(b"job-finished")
                client.through(END)
            if agent:
                client.finish(":agent-stop\r")
                client.through(b"Agent cancelled")
                client.through(END)
            client.finish(":q\r")
    values = samples[20:]
    p95 = sorted(values)[math.ceil(0.95 * len(values)) - 1]
    return dict(
        editor=editor_hash,
        worker=worker_hash,
        elapsed_ns=elapsed,
        median_ns=statistics.median(values),
        p95_ns=p95,
        warmup_ns=samples[:20],
        samples_ns=values,
        passed=0 < p95 < 16_000_000 and elapsed >= 5_000_000_000,
    )


if __name__ == "__main__":
    data = measure()
    (WORK / "motion.json").write_text(json.dumps(data, indent=2) + "\n")
    print("p95", data["p95_ns"], "ns")
    if not data["passed"]:
        raise SystemExit("motion limit exceeded")
