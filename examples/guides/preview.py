"""Try the original indentation guides and theme browser in a disposable editor."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / "reference/plugins"


def prepare(folder):
    if any(folder.iterdir()):
        raise ValueError("expected an empty preview directory")
    for plugin in ("indent_guides.lua", "theme_browser.lua"):
        shutil.copyfile(PLUGINS / plugin, folder / plugin)
    (folder / "config.toml").write_text('editing_model = "vim"\nwrap = false\n')
    (folder / "welcome.lua").write_text("""-- Red K1   /   Indentation guides
-- Press j to move down the levels. Watch the active guide brighten.
local function welcome(people)
    for _, person in ipairs(people) do
        if person.awake then
            print("Hello " .. person.name)
        end
    end
end

-- Try :ThemeBrowser then Down to preview the light theme.
-- Press Escape to cancel or Enter to keep it for this session.
-- Use :q to close this disposable copy.
""")


def command(editor, worker):
    return [
        str(editor),
        "--config",
        "config.toml",
        "--plugin-host",
        str(worker),
        "--plugin",
        "indent_guides.lua",
        "--grant-viewport",
        "indent_guides",
        "--plugin",
        "theme_browser.lua",
        "welcome.lua",
    ]


def main():
    with tempfile.TemporaryDirectory(prefix="red-guides-") as d:
        folder = Path(d).resolve()
        prepare(folder)
        env = dict(os.environ, HOME=str(folder), XDG_CONFIG_HOME=str(folder))
        env.pop("NO_COLOR", None)
        argv = command(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins")
        return subprocess.run(argv, cwd=folder, env=env).returncode


if __name__ == "__main__":
    raise SystemExit(main())
