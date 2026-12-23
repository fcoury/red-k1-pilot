"""Run the original reference picker against two disposable Rust files."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty preview directory")
    shutil.copyfile(ROOT / "reference/plugins/lsp_symbols.lua", root / "lsp_symbols.lua")
    server = root / "fixture"
    server.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("server.py").read_text()
    )
    server.chmod(0o700)
    (root / "main.rs").write_text("""fn distance(x: i32, y: i32) -> i32 {
    (x - y).abs()
}

// Press w on the first line, then run :LspReferences.
// Type geometry to filter, Enter to follow, Esc to cancel.
// This local demo matches words. Type :q to quit.

mod geometry;

fn main() {
    let width = distance(3, 8);
    println!("{}", geometry::area(width));
}
""")
    (root / "geometry.rs").write_text("""use super::distance;

pub fn area(width: i32) -> i32 {
    let height = distance(1, 7);
    width * height
}
""")


def command(root, editor, worker):
    return [
        str(editor),
        "--plugin-host",
        str(worker),
        "--plugin",
        "lsp_symbols.lua",
        "--grant-references",
        "lsp_symbols/LspReferences",
        "--lsp",
        str(root / "fixture"),
        "main.rs",
        "geometry.rs",
    ]


def main():
    with tempfile.TemporaryDirectory(prefix="red-references-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
