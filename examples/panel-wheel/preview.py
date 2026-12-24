"""Scroll 240 exported lines in a disposable two-file project."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
GRANT = "project_search/ProjectSearch"
FILES = {
    "start.rs": """// Wheel scrolling · Project Search Results
//
// Run :ProjectSearch and type `sky.stroke`.
// Wait for 240 matches, then press Ctrl-Q and Escape.
// Scroll over the list. The highlight moves only when needed.
// Press Enter to open the highlighted match or double-click a row.
// Press q to close the panel. Use :qa! to quit.

fn main() {}
""",
    "ink.rs": """// Draw the sky one stroke at a time.
// Wheel over the panel to scroll without opening a file.
// Escape returns to editing. Ctrl-W w refocuses the list.
// Double-click another row to jump again.
// Press q in the panel to close it. Use :qa! to quit.

struct Sky;
impl Sky { fn stroke(&self, _n: u32) {} }

fn main() {
    let sky = Sky;
"""
    + "".join(f"    sky.stroke({i:3}); // {i:03}\n" for i in range(1, 241))
    + "}\n",
    ".ignore": "start.rs\nred/\n*.lua\n",
}


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty folder")
    for name, body in FILES.items():
        (root / name).write_text(body)
    shutil.copyfile(ROOT / "reference/plugins/project_search.lua", root / "project_search.lua")


def command(editor, worker):
    return [
        editor,
        "--plugin-host",
        worker,
        "--plugin",
        "project_search.lua",
        "--grant-project-search",
        GRANT,
        "--grant-project-panel",
        GRANT,
        "--grant-project-open",
        GRANT,
        "--grant-project-panel-open",
        GRANT,
        "start.rs",
    ]


if __name__ == "__main__":
    # Red prints absolute locations in a 64-cell panel.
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
