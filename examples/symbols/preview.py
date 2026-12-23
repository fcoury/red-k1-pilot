"""Try Red's original document symbol picker in a disposable workspace."""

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
    (root / "sample.rs").write_text("""// Red K1   /   Document symbols
// Type :LspDocumentSymbols and press Enter.
// Filter by distance, then press Enter to jump.
// Escape cancels the picker. Use :q to finish.

struct Point {
    x: f64,
    y: f64,
}

fn origin() -> Point {
    Point { x: 0.0, y: 0.0 }
}

fn distance(point: Point) -> f64 {
    point.x.hypot(point.y)
}

fn main() {
    println!("{}", distance(origin()));
}
""")


def command(root, editor, worker):
    return [
        str(editor),
        "--plugin-host",
        str(worker),
        "--plugin",
        "lsp_symbols.lua",
        "--grant-symbols",
        "lsp_symbols/LspDocumentSymbols",
        "--lsp",
        str(root / "fixture"),
        "sample.rs",
    ]


def main():
    with tempfile.TemporaryDirectory(prefix="red-symbols-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
