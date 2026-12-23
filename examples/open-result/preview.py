"""Open verified Find in Files matches in a temporary Rust project."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/find-in-files/preview.py"))
FILES = dict(demo["FILES"])
FILES["src/main.rs"] = """// Find in Files
// Run :ProjectSearch and type the drawing method on line 12.
// Press Enter on the first result to open its definition.
// Use :bp to come back. Escape cancels a search.
// Enter :qa! to quit the temporary project.

""" + FILES["src/main.rs"].split("\n\n", 1)[1]


def prepare(root):
    demo["prepare"](root)
    (root / "src/main.rs").write_text(FILES["src/main.rs"])


def command(editor, worker):
    args = demo["command"](editor, worker)
    return [*args[:-1], "--grant-project-open", "project_search/ProjectSearch", args[-1]]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-open-") as folder:
        root = Path(folder).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
