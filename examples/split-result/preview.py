"""Open Find in Files matches in adjacent panes in a temporary Rust project."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/open-result/preview.py"))
FILES = dict(demo["FILES"])
FILES["src/main.rs"] = """// Find in Files · Split panes
// Run :ProjectSearch and type the drawing method on line 12.
// Ctrl-S opens below. Ctrl-V opens on the right. Enter opens here.
// Ctrl-W w switches focus. Run :close to return and try the other split.
// Escape cancels a search. Run :qa! to quit.

""" + FILES["src/main.rs"].split("\n\n", 1)[1]


def prepare(root):
    demo["prepare"](root)
    (root / "src/main.rs").write_text(FILES["src/main.rs"])


def command(editor, worker):
    args = demo["command"](editor, worker)
    return [*args[:-1], "--grant-project-split", "project_search/ProjectSearch", args[-1]]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-split-") as folder:
        root = Path(folder).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
