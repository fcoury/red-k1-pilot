"""Measure typing and erasing a reference filter while the server withholds results."""

import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g10"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def typing(exe, worker):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "lsp_symbols.lua").write_bytes(
            (ROOT / "reference/plugins/lsp_symbols.lua").read_bytes()
        )
        (root / "sample.rs").write_text("fn alpha() {}\n")
        server = root / "fixture"
        server.write_text(
            f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g10/server.py").read_text()
        )
        server.chmod(0o700)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            "lsp_symbols.lua",
            "--grant-references",
            "lsp_symbols/LspReferences",
            "--lsp",
            str(server),
            "sample.rs",
        ]

        def expect(name):
            until = time.monotonic() + 5
            while not (root / name).exists():
                if time.monotonic() > until:
                    raise TimeoutError(name)
                time.sleep(0.005)

        with terminal(exe, root, args) as (client, initial):
            if b"Loaded lsp_symbols" not in initial:
                client.through(b"Loaded lsp_symbols")
                client.through(END)
            expect("opened")
            client.finish(":LspReferences\r")
            client.through(b"Fetching references...")
            client.through(END)
            expect("request-0")
            samples = []
            start = time.perf_counter_ns()
            for i in range(120):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                os.write(client.master, b"z" if i % 2 == 0 else b"\x7f")
                marker = b"z" if i % 2 == 0 else b"Filter references"
                for _ in range(80):
                    if marker in client.through(END):
                        break
                else:
                    raise ValueError("missing query update")
                samples.append(time.perf_counter_ns() - before)
            queries = [json.loads(p.read_bytes()) for p in sorted(root.glob("request-*"))]
            if [r["method"] for r in queries] != ["textDocument/references"]:
                raise ValueError("typing issued a new request")
            os.write(client.master, b"\x1b")
            client.through(END)
            for request in queries:
                expect("cancel-" + str(request["id"]))
            time.sleep(0.1)
            client.finish(":q\r")
        return dict(
            warmups=20,
            keys=120,
            queries=len(queries),
            cancelled=1,
            samples_ns=samples[20:],
            median_ns=statistics.median(samples[20:]),
            p95_ns=sorted(samples[20:])[94],
        )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    exe = ROOT / ".work/phase9/release/red-k1"
    stats["typing"] = typing(exe, exe.with_name("red-k1-plugins"))
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(
        "p95 ns. Ordinary", stats["p95_ns"], "pending reference filter", stats["typing"]["p95_ns"]
    )
    if not stats["passed"] or not 0 < stats["typing"]["p95_ns"] < 16_000_000:
        raise SystemExit("latency threshold failed")
