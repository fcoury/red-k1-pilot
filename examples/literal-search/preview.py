"""Compare regex and literal searches in a temporary Rust project."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/split-result/preview.py"))
FILES = dict(demo["FILES"])
FILES[".ignore"] += "red/\n"
FILES["src/main.rs"] = """// Find in Files · Literal search
// Run :ProjectSearch and type the call on line 12 up to the first (.
// Regex finds three lines. Press Alt-R for the two literal matches.
// Try Alt-R again, then Enter to open a match or Esc to cancel.
// Ctrl-S and Ctrl-V open splits. Run :qa! to quit.

""" + FILES["src/main.rs"].split("\n\n", 1)[1]
FILES["src/main.rs"] += "\nfn sky_stroke() {}\n"


def prepare(root):
    demo["prepare"](root)
    (root / ".ignore").write_text(FILES[".ignore"])
    (root / "src/main.rs").write_text(FILES["src/main.rs"])


def command(editor, worker):
    args = demo["command"](editor, worker)
    return [
        *args[:-1],
        "--grant-project-toggle",
        "project_search/ProjectSearch",
        "--plugin-state",
        ".state",
        args[-1],
    ]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-literal-") as folder:
        root = Path(folder).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
