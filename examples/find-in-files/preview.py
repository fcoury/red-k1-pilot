"""Try the original Find in Files picker in a disposable Rust project."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "src/main.rs": """// Find in Files
// Type :ProjectSearch and press Enter.
// Search for the name of the drawing method.
// Use Down and Up to preview hits. Escape closes the picker.
// Enter :qa! to quit this temporary project.

mod canvas;
use canvas::Canvas;

fn main() {
    let mut sky = Canvas::new();
    sky.stroke(3);
    sky.stroke(8);
}
""",
    "src/canvas.rs": """pub struct Canvas {
    width: u32,
}

impl Canvas {
    pub fn new() -> Self { Self { width: 0 } }

    pub fn stroke(&mut self, width: u32) {
        self.width = width;
    }
}
""",
    "tests/draw.rs": """#[test]
fn first_line() {
    let mut page = Canvas::new();
    page.stroke(1);
}
""",
    ".ignore": "target/\n*.lua\n",
    "target/generated.rs": "ignored.stroke(99);\n",
}


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty directory")
    for filename, body in FILES.items():
        path = root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
    shutil.copyfile(ROOT / "reference/plugins/project_search.lua", root / "project_search.lua")


def command(editor, worker):
    return [
        editor,
        "--plugin-host",
        worker,
        "--plugin",
        "project_search.lua",
        "--grant-project-search",
        "project_search/ProjectSearch",
        "src/main.rs",
    ]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-find-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
