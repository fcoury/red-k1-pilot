"""Select an exported result or double-click to open a second disposable file."""

from pathlib import Path
import os
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
panel = runpy.run_path(str(ROOT / "examples/panel-open/preview.py"))
GRANT = panel["GRANT"]
FILES = {
    **panel["FILES"],
    ".ignore": panel["FILES"][".ignore"] + "start.rs\n",
    "start.rs": """// Project Search Results · Click to select, double-click to open
//
// 1. Run :ProjectSearch and search for `sky.stroke`.
// 2. Wait for 28 matches. Press Ctrl-Q, then Escape.
// 3. Click Clouds once. This file stays open.
// 4. Double-click Ridge. The editor opens ink.rs at line 14.
// 5. Press q to close the panel. Use :qa! to quit.

fn main() {}
""",
}


def prepare(root):
    panel["prepare"](root)
    (root / ".ignore").write_text(FILES[".ignore"])
    (root / "start.rs").write_text(FILES["start.rs"])


def command(editor, worker):
    return [*panel["command"](editor, worker)[:-1], "start.rs"]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="", dir="/private/tmp") as folder:
        root = Path(folder).resolve()
        prepare(root)
        (root / "red").mkdir()
        (root / "red/config.toml").write_text("wrap = false\n")
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
