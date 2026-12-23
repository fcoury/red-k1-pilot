"""Run Red's original symbol trail over one temporary Rust file."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = """mod canvas {
    pub struct Brush;

    impl Brush {
        pub fn stroke(&self, pressure: u8) -> u8 {
            let strength = pressure.min(100);
            strength * 2
        }

        pub fn clear(&self) {
            println!("Canvas cleared");
        }
    }
}

fn main() {
    let brush = canvas::Brush;
    brush.clear();
}

// Try 7G, 11G and 17G. Press gg to go back.
// The local fixture recognizes this example. Use :q! to leave.
"""


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty preview directory")
    shutil.copyfile(ROOT / "reference/plugins/barbecue.lua", root / "barbecue.lua")
    (root / "src").mkdir()
    (root / "src/scene.rs").write_text(SOURCE)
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
        "--grant-breadcrumb-symbols",
        "barbecue",
        "--lsp",
        str(root / "fixture"),
        "src/scene.rs",
    ]


def main():
    with tempfile.TemporaryDirectory(prefix="red-symbol-trail-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
