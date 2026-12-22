"""Open two disposable files using Red's unchanged ready callback."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "reference/plugins/session_restore.lua"


def prepare(folder):
    # Only write in a freshly created directory. No user state is needed.
    folder = folder.resolve()
    if any(folder.iterdir()):
        raise ValueError("expected an empty preview directory")
    (folder / "welcome.md").write_text("""# Red K1    /    Session restore

The plugin reopened two files and restored the cursor on this line.

    :bn        Switch to the saved position in notes.txt
    :bp        Return here
    :qa!       Exit the demo without saving

Both files are disposable copies. This preview never saves a new session.
""")
    (folder / "notes.txt").write_text("""A second buffer

The cursor was saved on the next line.
This line has its own remembered column.

Type :bp to go back to welcome.md.
""")
    (folder / "config.toml").write_text('editing_model = "vim"\nwrap = false\n')
    shutil.copyfile(PLUGIN, folder / PLUGIN.name)
    buffers = []
    for index, (file, x, y) in enumerate([("notes.txt", 5, 3), ("welcome.md", 11, 2)]):
        buffers.append(
            dict(index=index, path=file, dirty=False, cursor=dict(x=x, y=y), viewport_top=0)
        )
    view = dict(kind="window", buffer_index=1, vtop=0, vleft=0, cx=11, cy=2, vx=0, wrap=False)
    saved = dict(
        version=2,
        cwd=str(folder),
        saved_at=1,
        buffers=buffers,
        current_buffer_index=1,
        window_layout=dict(active_window_id=0, root=view),
        panels=dict(panels=[], focused=None),
    )
    data = dict(red_plugin_state=1, owners=dict(session_restore=dict(latest=saved)))
    with (folder / "session.json").open("x") as f:
        os.fchmod(f.fileno(), 0o600)
        json.dump(data, f, indent=2)


def command(editor, worker):
    return [
        str(editor),
        "--config",
        "config.toml",
        "--plugin-host",
        str(worker),
        "--plugin",
        PLUGIN.name,
        "--plugin-state",
        "session.json",
        "--grant-restore",
        "session_restore",
    ]


def main():
    editor = ROOT / "bin/red-k1"
    worker = ROOT / "bin/red-k1-plugins"
    if not all(p.is_file() for p in (editor, worker, PLUGIN)):
        raise SystemExit("Build both binaries and prepare the pinned Red reference first.")
    with tempfile.TemporaryDirectory(prefix="red-restore-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        return subprocess.run(command(editor, worker), cwd=root, env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())
