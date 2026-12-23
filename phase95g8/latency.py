"""Measure ordinary motion and filter response during 64 real picker updates."""

import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95g8"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def filtering(exe, worker):
    sys.path.insert(0, str(ROOT / "phase7"))
    from pty_checks import terminal, END

    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for name, src in [("fixture", "phase95g7/server.py"), ("peer", "phase95g8/proxy_z.py")]:
            path = root / name
            path.write_text(f"#!{sys.executable} -ISBu\n" + (ROOT / src).read_text())
            path.chmod(0o700)
        (root / "control").write_text(
            json.dumps(dict(worker=str(worker), scenario="paced", index=0))
        )
        (root / "lsp_symbols.lua").write_bytes(
            (ROOT / "reference/plugins/lsp_symbols.lua").read_bytes()
        )
        (root / "sample.rs").write_text("".join(f"fn item{i:04d}() {{}}\n" for i in range(4096)))
        symbols = []
        for i in range(4096):
            pos = dict(start=dict(line=i, character=3), end=dict(line=i, character=11))
            symbols.append(dict(name=f"item{i:04d}", kind=12, range=pos, selectionRange=pos))
        (root / "response-0").write_text(json.dumps(dict(result=symbols)))
        args = [
            "--plugin-host",
            str(root / "peer"),
            "--plugin",
            "lsp_symbols.lua",
            "--grant-symbols",
            "lsp_symbols/LspDocumentSymbols",
            "--lsp",
            str(root / "fixture"),
            "sample.rs",
        ]
        with terminal(exe, root, args) as (client, initial):
            if b"Loaded lsp_symbols" not in initial:
                client.through(b"Loaded lsp_symbols")
                client.through(END)
            client.finish(":LspDocumentSymbols\r")
            client.through(b"Loading 0/4096 symbols")
            client.through(END)
            samples = []
            start = time.perf_counter_ns()
            for i in range(60):
                delay = (start + i * 1_000_000_000 // 60 - time.perf_counter_ns()) / 1e9
                if delay > 0:
                    time.sleep(delay)
                before = time.perf_counter_ns()
                os.write(client.master, b"z" if i % 2 == 0 else b"\x7f")
                # ANSI styles separate the prompt from the inserted z.
                # Neither the generated source nor any label contains z.
                marker = b"z" if i % 2 == 0 else b"Filter document symbols"
                while marker not in client.through(END):
                    pass
                samples.append(time.perf_counter_ns() - before)
            events = len((root / "trace").read_text().splitlines())
            if not 1 < events < 64:
                raise ValueError(f"need concurrent updates, observed {events}")
            # Each intermediate status ends in the same count.
            for _ in range(150):
                tail = client.through(END)
                if b"4096 symbols" in tail and b"Loading " not in tail:
                    break
            else:
                raise ValueError("missing final status")
            if len((root / "trace").read_text().splitlines()) != 64:
                raise ValueError("incomplete worker exchange")
            os.write(client.master, b"\x1b")
            client.through(END)
            time.sleep(0.1)
            client.finish(":q\r")
        return dict(
            warmups=20,
            keys=60,
            batches_during_typing=events,
            batches=64,
            samples_ns=samples[20:],
            median_ns=statistics.median(samples[20:]),
            p95_ns=sorted(samples[20:])[37],
        )


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    stats = measure(info["host"], listen=True, package=ROOT / "examples/packages/visits")
    stats["ordered_callbacks"] = 320
    exe = ROOT / ".work/phase9/release/red-k1"
    stats["filter"] = filtering(exe, exe.with_name("red-k1-plugins"))
    (WORK / "motion.json").write_text(json.dumps(stats, indent=2) + "\n")
    print("p95 in ns. Ordinary", stats["p95_ns"], "filter", stats["filter"]["p95_ns"])
    if not stats["passed"] or not 0 < stats["filter"]["p95_ns"] < 16_000_000:
        raise SystemExit("latency threshold failed")
