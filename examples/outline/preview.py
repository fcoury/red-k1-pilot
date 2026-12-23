"""Browse a generated Rust module through the same local server as the small demo."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SMALL = runpy.run_path(str(ROOT / "examples/symbols/preview.py"))
command = SMALL["command"]


def prepare(root):
    SMALL["prepare"](root)
    header = """// Red K1   /   Incremental outline
// Run :LspDocumentSymbols and type step_1023.
// Enter jumps to the last function. Escape cancels a search.
// This local file and its language server are disposable. Type :q to finish.

"""
    body = "".join(f"fn step_{i:04d}() -> usize {{ {i} }}\n" for i in range(1024))
    (root / "sample.rs").write_text(header + body)


def main():
    with tempfile.TemporaryDirectory(prefix="red-outline-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
