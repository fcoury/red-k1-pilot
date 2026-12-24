"""Explore ignored project matches in a disposable Rust project."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
FILES = {
    "src/main.rs": """// Find in Files · Ignored files
// Run :ProjectSearch and type sky, a dot, then stroke.
// Press Alt-I to search target/brush.rs. You should see three hits.
// Press Alt-R to match the dot literally. Two calls remain.
// Press F6 to reset. Alt-I then Alt-H adds a fourth hit in .cache.rs.
// Enter opens the selected match. Escape cancels. Use :qa! to quit.

fn main() {
    println!("Canvas ready");
}
""",
    "target/brush.rs": """use crate::Canvas;

pub fn sky_stroke(sky: &mut Canvas) {
    sky.stroke(3);
    sky.stroke(8);
}
""",
    "target/.cache.rs": "sky.stroke(99);\n",
    ".ignore": "red/\n*.lua\ntarget/\n",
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
        "--grant-project-open",
        "project_search/ProjectSearch",
        "--grant-project-toggle",
        "project_search/ProjectSearch",
        "--grant-project-hidden",
        "project_search/ProjectSearch",
        "--grant-project-ignored",
        "project_search/ProjectSearch",
        "--plugin-state",
        ".state",
        "src/main.rs",
    ]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-ignored-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
