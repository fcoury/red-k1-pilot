"""Two disposable Rust sources with independent symbol trails and a local stdio fixture."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "src/canvas.rs": """mod canvas {
    pub struct Brush;

    impl Brush {
        pub fn stroke(&self) {
            let width = 2;
            println!("{width}");
        }

        pub fn clear(&self) {
            println!("Clear");
        }
    }
}

// :split src/palette.rs
// 7G visits a method. Ctrl-W w changes focus.
// Try 11G in the other pane. :qa! exits.
""",
    "src/palette.rs": """mod palette {
    pub struct Color;

    impl Color {
        pub fn blend(&self) {
            let opacity = 80;
            println!("{opacity}");
        }

        pub fn invert(&self) {
            println!("Invert");
        }
    }
}

// Press 7G or 11G to follow a method.
// Ctrl-W w changes focus. :qa! exits.
""",
}


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty project")
    shutil.copyfile(ROOT / "reference/plugins/barbecue.lua", root / "barbecue.lua")
    (root / "src").mkdir()
    for path, text in FILES.items():
        (root / path).write_text(text)
    peer = root / "fixture"
    peer.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("server.py").read_text()
    )
    peer.chmod(0o700)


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
        "--grant-split-symbols",
        "barbecue",
        "--lsp",
        str(root / "fixture"),
        *FILES,
    ]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-split-symbols-") as directory:
        root = Path(directory).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
