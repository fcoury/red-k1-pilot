"""Run the existing two-document fixture with the split navigation grant."""

from pathlib import Path
import os
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/split-symbols/preview.py"))
FILES = {
    "src/canvas.rs": demo["FILES"]["src/canvas.rs"].split("// :split")[0]
    + """// Press 11G, then :split src/palette.rs
// Press 7G in the lower pane.
// Click Brush above, then Color below. Use :qa! to quit.
""",
    "src/palette.rs": demo["FILES"]["src/palette.rs"].split("// Press")[0]
    + """// Click a name in either bar to focus that pane and jump.
// Ctrl-W w switches focus. Use :qa! to exit.
""",
}


def prepare(root):
    demo["prepare"](root)
    for path, source in FILES.items():
        (root / path).write_text(source)


def command(root, editor, worker):
    args = demo["command"](root, editor, worker)
    return [*args[: -len(FILES)], "--grant-split-jumps", "barbecue", *FILES]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-split-jumps-") as directory:
        root = Path(directory).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
