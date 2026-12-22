"""Save a real session on exit and reopen it once in a disposable directory."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "reference/plugins/session_restore.lua"


def prepare(folder):
    if any(folder.iterdir()):
        raise ValueError("expected an empty preview directory")
    shutil.copyfile(PLUGIN, folder / PLUGIN.name)
    (folder / "config.toml").write_text('editing_model = "vim"\nwrap = false\n')
    (folder / "welcome.md").write_text("""# Red K1   /   Session save

Switch to notes.txt with :bn and move the cursor with j and l.
On the first launch, :q saves the session and starts a second editor.

The second launch has no file arguments. Check the file and cursor,
then use :bp to come back here. Type :q to finish.

These files are disposable. The demo only remembers clean file positions.
""")
    (folder / "notes.txt").write_text("""A second buffer

Choose a line to remember.
Try this line, or go down one more.
Then press :q and Enter.

On the second launch check the position at the bottom right.
Use :bp to return to welcome.md, or :q to finish.
""")


def command(editor, worker, saving):
    args = [
        str(editor),
        "--config",
        "config.toml",
        "--plugin-host",
        str(worker),
        "--plugin",
        PLUGIN.name,
        "--plugin-state",
        "session.json",
    ]
    if saving:
        return [*args, "--grant-session-save", "session_restore", "welcome.md", "notes.txt"]
    return [*args, "--grant-restore", "session_restore"]


def main():
    editor, worker = ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"
    if not all(p.is_file() for p in (editor, worker, PLUGIN)):
        raise SystemExit("Build both binaries and prepare the pinned Red reference first.")
    with tempfile.TemporaryDirectory(prefix="red-session-") as d:
        folder = Path(d).resolve()
        prepare(folder)
        env = dict(os.environ, HOME=str(folder), XDG_CONFIG_HOME=str(folder))
        env.pop("NO_COLOR", None)
        for saving in (True, False):
            state = subprocess.run(command(editor, worker, saving), cwd=folder, env=env)
            if state.returncode or not (folder / "session.json").is_file():
                return state.returncode or 1
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
