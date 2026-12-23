"""Open a disposable two-file workspace with the original file trail plugin."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "src/canvas.rs": """// Type :vsplit docs/notes.md and press Enter.
// Press Ctrl-W then w to change focus.
// Use :bn to change one pane and :close to keep the other.
// Try :split docs/notes.md for stacked panes. Use :qa! to quit.

struct Canvas {
    width: usize,
    height: usize,
}

impl Canvas {
    fn area(&self) -> usize {
        self.width * self.height
    }
}
""",
    "docs/notes.md": """# Canvas notes

The file trail belongs to this pane.
Resize the terminal to clip the two paths independently.

## Try it

- Ctrl-W then w changes focus.
- :close removes the focused pane.
- :qa! exits the demo.
""",
}


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty project")
    shutil.copyfile(ROOT / "reference/plugins/barbecue.lua", root / "barbecue.lua")
    for path, source in FILES.items():
        (root / path).parent.mkdir()
        (root / path).write_text(source)


def command(root, editor, worker):
    return [
        str(editor),
        "--plugin-host",
        str(worker),
        "--plugin",
        "barbecue.lua",
        "--grant-breadcrumbs",
        "barbecue",
        "--grant-split-breadcrumbs",
        "barbecue",
        *FILES,
    ]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-split-trails-") as directory:
        root = Path(directory).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        result = subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), env=env, cwd=root
        )
        raise SystemExit(result.returncode)
