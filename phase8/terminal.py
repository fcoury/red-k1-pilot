"""Run a real terminal and local files in a disposable home for each scenario."""

from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import tomllib
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase8"
RED = ROOT / ".work/bin"
PLUGINS = sorted(tomllib.loads((ROOT / "reference/default_config.toml").read_text())["plugins"])


def configure(root, settings, server):
    home = root / "red"
    home.mkdir(exist_ok=True)
    (home / "config.toml").write_text(f"""disabled_plugins = {json.dumps(PLUGINS)}
splash = false
show_whats_new = false
disable_ai = true
fetch_release_notes = false
{settings}
[key_hints]
enabled = false
[statusline]
left = ["mode", "filename"]
right = ["position"]
[statusline.icons]
style = "none"
[clipboard]
enabled = false
[updates]
mode = "off"
[lsp]
enabled = {str(server is not None).lower()}
[formatting]
on_save = false
[completion]
auto_trigger = false
""")
    if server:
        with (home / "config.toml").open("a") as f:
            f.write(
                "\n[lsp.servers.rust]\ncommand = "
                + json.dumps(str(server))
                + '\nargs = []\nlanguage_id = "rust"\nfile_extensions = ["rs"]\nroot_markers = []\n'
            )


def environment(root):
    d = str(root)
    return dict(
        HOME=d,
        XDG_CONFIG_HOME=d,
        XDG_CACHE_HOME=d,
        TMPDIR=d,
        LANG="en_US.UTF-8",
        TERM="xterm-256color",
        COLORTERM="truecolor",
        USER="pilot",
        PATH="/usr/bin:/bin",
    )


@contextmanager
def launch(program, root, files, settings="wrap = false", server=None):
    configure(root, settings, server)
    sock = "pilot-" + uuid.uuid4().hex
    cmd = [str(program)]
    if program.name == "red":
        cmd += ["--root", str(root)]
    cmd += files
    tmux = shutil.which("tmux")

    def run(*args, check=True, stdin=None):
        p = subprocess.run(
            [tmux, "-L", sock, "-f", "/dev/null", *args],
            cwd=root,
            env=environment(root),
            capture_output=True,
            text=True,
            timeout=10,
            input=stdin,
        )
        if check and p.returncode:
            raise RuntimeError(p.stderr)
        return p.stdout

    try:
        run("new-session", "-d", "-x", "80", "-y", "24", "-s", "pilot", *cmd)
        run("set-option", "-t", "pilot", "remain-on-exit", "on")
        yield run
    finally:
        run("kill-server", check=False)


def rows(run, ansi=False):
    return run("capture-pane", "-p", *(["-e"] if ansi else []), "-t", "pilot").splitlines()


def send(run, keys):
    for text in keys.split("<Esc>")[:-1]:
        if text:
            run("send-keys", "-t", "pilot", "-l", text)
        run("send-keys", "-t", "pilot", "Escape")
        time.sleep(0.07)
    text = keys.split("<Esc>")[-1]
    if text:
        run("send-keys", "-t", "pilot", "-l", text)


def wait(run, predicate, seconds=6):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        screen = rows(run)
        if predicate(screen):
            return screen
        if run("display-message", "-p", "-t", "pilot", "#{pane_dead}").strip() == "1":
            break
        time.sleep(0.015)
    raise RuntimeError(f"screen condition unmet {screen[:2]} / {screen[-2:]}")


def start(run):
    return wait(run, lambda s: len(s) == 24 and ("NORMAL" in s[-2] or "NOR 1/1" in s[-2]))
