"""Supplementary public-interface check. Run Red's own bracketed-paste PTY replay."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from build import MODES, REF, WORK, check_source
from cases import sandbox
from compare import equal


def run(mode, lsp):
    with tempfile.TemporaryDirectory(prefix="rkp-pty-", dir="/private/tmp") as d:
        root = Path(d)
        scripts = root / "scripts"
        scripts.mkdir()
        shutil.copy(REF / "default_config.toml", root)
        for name in ("edit_replay_lsp.py", "perf_trace.py"):
            shutil.copy(REF / "scripts" / name, scripts)
        # Keep the replay and its independent saved-file/LSP assertions intact.
        # Disable the installed editor's automatic updater and native clipboard.
        driver = "edit_replay_bench.py"
        original = (REF / "scripts" / driver).read_text()
        marker = '            f"[lsp]\\nenabled'
        equal(1, original.count(marker), "config marker")
        settings = '            "[updates]\\nmode = \\"off\\"\\n[clipboard]\\nenabled = false\\n"\n'
        (scripts / driver).write_text(original.replace(marker, settings + marker))
        output = subprocess.check_output(
            [
                sys.executable,
                "-B",
                str(scripts / driver),
                "--binary",
                str(WORK / "bin" / mode / "red"),
                "--scenario",
                "paste",
                "--unicode",
                "--crlf",
                "--lsp",
                lsp,
                "--timeout",
                "20",
            ],
            cwd=root,
            env=sandbox(root),
            timeout=90,
        )
        result = json.loads(output)
        equal(1, result["lsp_notifications"], "LSP notifications")
        equal(1, result[f"lsp_{lsp}"], "LSP delivery mode")
        return {
            k: result[k]
            for k in (
                "chars",
                "lines",
                "unicode",
                "crlf",
                "lsp",
                "lsp_full",
                "lsp_incremental",
                "lsp_notifications",
            )
        }


if __name__ == "__main__":
    check_source()
    results = {}
    for mode in MODES:
        for lsp in ("full", "incremental"):
            results[f"{mode}-{lsp}"] = run(mode, lsp)
            equal(results[f"debug-{lsp}"], results[f"{mode}-{lsp}"], "terminal replay")
            print(f"{mode}-{lsp}: saved bytes, LSP contents and notification passed", flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
    check_source()
