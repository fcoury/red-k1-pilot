"""Open exported matches in a disposable Rust project."""

from pathlib import Path
import os
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
GRANT = "project_search/ProjectSearch"
LAYERS = (
    "Sky",
    "Clouds",
    "Ridge",
    "Cliffs",
    "Dunes",
    "Shade",
    "Pines",
    "Boughs",
    "Leaves",
    "Hills",
    "Water",
    "Waves",
    "Rocks",
    "Foam",
    "Shore",
    "Sand",
    "Shells",
    "Grass",
    "Oaks",
    "Pond",
    "Reeds",
    "Flags",
    "Birds",
    "Boats",
    "Kites",
    "Mist",
    "Sunset",
    "Stars",
)
FILES = {
    "ink.rs": """// Find in Files · Open a panel result
// Run :ProjectSearch and type the call name on line 12, before (.
// Wait for 28 matches, then press Ctrl-Q and Escape.
// Press j and Enter to jump to Clouds. Try G and Enter for Stars.
// Press q to close the panel. Use :qa! to quit.

struct Sky;
impl Sky { fn stroke(&self, _n: u32) {} }

fn main() {
    let sky = Sky;
"""
    + "".join(f"    sky.stroke({i:2}); // {name}\n" for i, name in enumerate(LAYERS, 1))
    + "}\n",
    ".ignore": "red/\n*.lua\n",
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
        "ink.rs",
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
