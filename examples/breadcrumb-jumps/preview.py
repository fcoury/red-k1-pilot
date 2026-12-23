"""Run the original clickable symbol bar with a temporary file and a local outline provider."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/symbol-breadcrumbs/preview.py"))
SOURCE = demo["SOURCE"].split("// Try")[0] + """// Press 7G. Click Brush or stroke above the text.
// Try 11G, then click clear. Use :q! to leave.
"""


def prepare(root):
    demo["prepare"](root)
    (root / "src/scene.rs").write_text(SOURCE)


def command(root, editor, worker):
    args = demo["command"](root, editor, worker)
    return [*args[:-1], "--grant-breadcrumb-jumps", "barbecue", args[-1]]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-click-") as folder:
        root = Path(folder).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        result = subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        )
        raise SystemExit(result.returncode)
