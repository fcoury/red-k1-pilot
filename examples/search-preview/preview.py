"""Explore Find in Files previews in a temporary Rust project."""

import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/literal-search/preview.py"))
FILES = dict(demo["FILES"])
STROKES = (
    "Dawn",
    "Clouds",
    "Horizon",
    "Cliffs",
    "Dunes",
    "Shadows",
    "Pines",
    "Branches",
    "Leaves",
    "Distant hills",
    "Water",
    "Ripples",
    "Rocks",
    "Foam",
    "Shore",
    "Sand",
    "Shells",
    "Footprints",
)
FILES["src/main.rs"] = """// Find in Files · Preview
// Run :ProjectSearch and type the call on line 12 up to the first (.
// Use Down and PageDown to move. Alt-P or F4 hides the preview.
// Press the other shortcut to bring it back. Enter opens the match.
// Ctrl-S and Ctrl-V open splits. Use :qa! to quit.

mod canvas;
use canvas::Canvas;

fn main() {
    let mut sky = Canvas::new();
""" + "".join(f"    sky.stroke({i:2}); // {label}\n" for i, label in enumerate(STROKES, 1)) + "}\n"


def prepare(root):
    demo["prepare"](root)
    (root / "src/main.rs").write_text(FILES["src/main.rs"])


def command(editor, worker):
    return demo["command"](editor, worker)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-preview-") as folder:
        root = Path(folder).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
