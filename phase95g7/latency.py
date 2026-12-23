"""Time native cursor repaints while a document symbol result is outstanding."""

import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g7"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def pending(exe):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "lsp_symbols.lua").write_bytes(
            (ROOT / "reference/plugins/lsp_symbols.lua").read_bytes()
        )
        (root / "sample.rs").write_text("".join(f"fn name_{i}() {{}}\n" for i in range(180)))
        server = root / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g7/server.py").read_text()
        )
        server.chmod(0o700)
        args = [
            "--plugin-host",
            str(exe.with_name("red-k1-plugins")),
            "--plugin",
            "lsp_symbols.lua",
            "--grant-symbols",
            "lsp_symbols/LspDocumentSymbols",
            "--lsp",
            str(server),
            "sample.rs",
        ]

        def await_file(name):
            until = time.monotonic() + 5
            while not (root / name).exists():
                if time.monotonic() > until:
                    raise TimeoutError(name)
                time.sleep(0.01)

        with terminal(exe, root, args) as (client, initial):
            if b"Loaded lsp_symbols" not in initial:
                client.through(b"Loaded lsp_symbols")
                client.through(END)
            await_file("opened")
            client.finish(":LspDocumentSymbols\r")
            await_file("request-0")
            samples = []
            start = time.perf_counter_ns()
            for i in range(120):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                os.write(client.master, b"j")
                client.through(f" {i+2}:1 ".encode())
                client.through(END)
                samples.append(time.perf_counter_ns() - before)
            if (root / "cancel").exists():
                raise ValueError("request cancelled during cursor movement")
            os.write(client.master, b"\x1b")
            await_file("cancel")
            if (
                json.loads((root / "cancel").read_bytes())
                != json.loads((root / "request-0").read_bytes())["id"]
            ):
                raise ValueError("wrong request cancelled")
            client.finish(":q\r")
    return dict(
        warmups=20,
        positions=len(samples),
        cancelled=True,
        samples_ns=samples[20:],
        median_ns=statistics.median(samples[20:]),
        p95_ns=sorted(samples[20:])[94],
    )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    stats["pending"] = pending(ROOT / ".work/phase9/release/red-k1")
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("p95 in ns. Ordinary", stats["p95_ns"], "pending", stats["pending"]["p95_ns"])
    if not stats["passed"] or not 0 < stats["pending"]["p95_ns"] < 16_000_000:
        raise SystemExit("motion threshold failed")
