"""Try Red's original inlay hints in a disposable workspace."""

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
    shutil.copyfile(ROOT / "reference/plugins/inlay_hints.lua", root / "inlay_hints.lua")
    server = root / "fixture"
    server.write_text(
        f"#!{sys.executable} -ISBu\n" + Path(__file__).with_name("server.py").read_text()
    )
    server.chmod(0o700)
    (root / "red").mkdir()
    (root / "red/config.toml").write_text("[plugin_config.inlay_hints]\nparameter_hints = true\n")
    (root / "sample.rs").write_text("""// Red K1   /   Inlay hints
// The italic notes after each line are supplied by the plugin.
// Change 12 to 12.5 and press Escape to see the hint change.
// Type :plugin-unload inlay_hints to hide the notes. Quit with :q!

fn area(width: i32, height: i32) -> i32 {
    width * height
}

fn main() {
    let width = 12;
    let height = 8;
    let label = "floor";
    let total = area(width, height);
    println!("{label} = {total}");
}
""")


def command(root, editor, worker):
    return [
        str(editor),
        "--plugin-host",
        str(worker),
        "--plugin",
        "inlay_hints.lua",
        "--grant-inlay-hints",
        "inlay_hints",
        "--lsp",
        str(root / "fixture"),
        "sample.rs",
    ]


def main():
    with tempfile.TemporaryDirectory(prefix="red-hints-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(
            command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
        ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
