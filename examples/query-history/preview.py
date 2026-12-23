"""Browse two sample searches and recover your draft in a temporary Rust project."""

import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
demo = runpy.run_path(str(ROOT / "examples/split-result/preview.py"))
FILES = dict(demo["FILES"])
FILES["src/main.rs"] = """// Find in Files · Query history
// Run :ProjectSearch and type a draft.
// Press Ctrl-H twice to recall the two saved searches.
// Ctrl-L moves forward and restores your draft. Enter opens a hit.
// Escape cancels a search. Run :qa! to quit.

""" + FILES["src/main.rs"].split("\n\n", 1)[1]


def prepare(root):
    demo["prepare"](root)
    (root / "src/main.rs").write_text(FILES["src/main.rs"])
    queries = {str(root.resolve()): ["width", "stroke"]}
    owner = {"picker_history_by_cwd": queries}
    state = root / ".state"
    state.write_text(json.dumps({"red_plugin_state": 1, "owners": {"project_search": owner}}))
    state.chmod(0o600)


def command(editor, worker):
    args = demo["command"](editor, worker)
    return [*args[:-1], "--plugin-state", ".state", args[-1]]


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="red-history-") as folder:
        root = Path(folder).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        raise SystemExit(
            subprocess.run(
                command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        )
