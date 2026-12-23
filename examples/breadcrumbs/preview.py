"""Display the original Lua breadcrumb bar over a disposable project."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "crates/canvas/src/palette.rs": """// Red K1   /   File breadcrumbs
//
// Use :bn and :bp to move between three files.
// Resize the terminal to see the start of a long path clip.
// :plugin-unload barbecue gives the top row back to the editor.
// Use :q to close this example.

pub struct Color(pub u8, pub u8, pub u8);

pub const INK: Color = Color(16, 16, 20);
pub const PAPER: Color = Color(250, 248, 247);

pub fn foreground(light: bool) -> Color {
    if light { INK } else { PAPER }
}
""",
    "docs/guides/design/terminal/colors.md": """# Terminal colors

| Role | Dark | Light |
| --- | --- | --- |
| Background | #101014 | #FAF8F7 |
| Text | #D8D8DE | #2B2A30 |

Use :bn for the example theme or :bp to go back.
""",
    "examples/themes/terminal/overrides/high-contrast/desktop/editor/night.json": """{
  "name": "Night",
  "background": "#101014",
  "foreground": "#D8D8DE"
}
""",
}


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty preview directory")
    shutil.copyfile(ROOT / "reference/plugins/barbecue.lua", root / "barbecue.lua")
    for name, body in FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)


def command(root, editor, worker):
    return [
        str(editor),
        "--plugin-host",
        str(worker),
        "--plugin",
        "barbecue.lua",
        "--grant-breadcrumbs",
        "barbecue",
        *FILES,
    ]


def main():
    with tempfile.TemporaryDirectory(prefix="red-breadcrumbs-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
