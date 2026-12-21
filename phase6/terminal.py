"""Compare visible terminal rows in two isolated tmux sessions."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, WORK, REF, ROOT, oracle
from harness import sha, replay, cells, VERTICAL, HORIZONTAL, FOCUS, resize
from measure import read_until, terminal
from show import END, OPEN, notebook, paint

RED = ROOT / ".work/bin/release/red"


@contextmanager
def launch(original, text, helix=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        home = root / "red"
        home.mkdir()
        plugins = sorted(tomllib.loads((REF / "default_config.toml").read_text())["plugins"])
        (home / "config.toml").write_text(f"""editing_model = "{'helix' if helix else 'vim'}"
disabled_plugins = {json.dumps(plugins)}
splash = false
show_whats_new = false
wrap = false
scrolloff = 3
fetch_release_notes = false
disable_ai = true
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
enabled = false
[formatting]
on_save = false
[completion]
auto_trigger = false
""")
        if original:
            file = root / "notes.txt"
            file.write_text(text)
            cmd = [RED, "--root", d, file]
        else:
            cmd = [sys.executable, "-B", HERE / "show.py", "--text", text]
            if helix:
                cmd.append("--helix")
        sock = "red-pilot-" + uuid.uuid4().hex
        env = dict(
            HOME=d,
            TMPDIR=d,
            XDG_CONFIG_HOME=d,
            XDG_CACHE_HOME=d,
            LANG="en_US.UTF-8",
            PATH="/usr/bin:/bin",
            TERM="xterm-256color",
            USER="pilot",
            COLORTERM="truecolor",
        )
        tmux = shutil.which("tmux")

        def run(*args, check=True):
            result = subprocess.run(
                [tmux, "-L", sock, "-f", "/dev/null", *args],
                env=env,
                cwd=root,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode and check:
                raise RuntimeError(result.stderr)
            return result.stdout

        try:
            run("new-session", "-d", "-x", "80", "-y", "24", "-s", "pilot", *cmd)
            yield run
        finally:
            run("kill-server", check=False)


def wait(run, expected):
    until = time.monotonic() + 8
    while True:
        seen = run("capture-pane", "-p", "-t", "pilot").splitlines()
        if expected == seen:
            return
        if time.monotonic() >= until:
            diff = [(i, a, b) for i, (a, b) in enumerate(zip(expected, seen)) if a != b]
            raise ValueError(f"screen mismatch, height {len(seen)}: {diff[:3]}")
        time.sleep(0.04)


def journeys():
    text = "alpha beta\ngamma delta\nthird row\n"
    yield "edit", 80, 24, 0, text, ["i", "X", 27, "u", 18, VERTICAL, "j", FOCUS, "l"]
    yield "scroll", 80, 24, 0, "".join(f"Line {i:02} of notes\n" for i in range(1, 46)), [
        *"23j",
        resize(70, 15),
        "k",
    ]
    yield "horizontal", 80, 24, 0, text, [HORIZONTAL, "j", FOCUS]
    yield "helix", 80, 24, 1, text, list("vlduU")


def action(run, key):
    if key in (VERTICAL, HORIZONTAL, FOCUS):
        run("send-keys", "-t", "pilot", "C-w", {VERTICAL: "v", HORIZONTAL: "s", FOCUS: "w"}[key])
    elif isinstance(key, int) and key >= 0x200000:
        run("resize-window", "-t", "pilot", "-x", str((key >> 8) & 255), "-y", str(key & 255))
    elif key in (18, 27):
        run("send-keys", "-t", "pilot", {18: "C-r", 27: "Escape"}[key])
    else:
        run("send-keys", "-t", "pilot", "-l", key)


def check_terminal(original, case, frames):
    name, _, _, model, text, events = case
    with launch(original, text, model) as run:
        for i, frame in enumerate(frames):
            if i:
                action(run, events[i - 1])
            expected = ["".join(cell[3] for cell in row).rstrip(" ") for row in cells(frame)]
            try:
                wait(run, expected)
            except ValueError as exc:
                raise ValueError(f"{name} step {i}: {exc}") from exc
            if i == 0:
                ansi = run("capture-pane", "-p", "-e", "-t", "pilot")
                for code in ("38;2;216;216;222", "48;2;16;16;20", "48;2;229;72;77"):
                    if code not in ansi:
                        raise ValueError(f"missing truecolor {code}")
        if original:
            run("send-keys", "-t", "pilot", ":", "q", "a", "!", "Enter")
        else:
            run("send-keys", "-t", "pilot", "C-q")
        end = time.monotonic() + 5
        while run("list-panes", "-t", "pilot", check=False):
            if time.monotonic() > end:
                raise RuntimeError(f"{name} did not exit")
            time.sleep(0.05)
    return len(frames)


def check_preview():
    # Exercise the actual practice notes and terminal key decoding. Include
    # arrow escape sequences, raw UTF-8, Insert, Escape and history replay.
    keys = "jki👋漢\x1bu\x12"
    events = [b"\x1b[B", b"\x1b[A", *(key.encode() for key in keys[2:])]
    case = ("practice", 80, 24, 0, notebook(False), keys)
    frames = replay(oracle("release"), [case])[0][1]
    with terminal(80, 24) as (master, _):
        previous = None
        for i, frame in enumerate(frames):
            data, previous, _ = paint(frame, previous)
            if i:
                os.write(master, events[i - 1])
            if read_until(master, END) != (data if i else OPEN + data):
                raise ValueError(f"practice notes differ at key {i}")
    return {"matched_flushes": len(frames), "terminal_restored": True}


def main():
    from check import executable, snapshot
    from freeze import fixed

    fixed()
    verified = json.loads((WORK / "verified.json").read_bytes())
    if (
        snapshot() != verified["sources"]
        or sha(executable("release").read_bytes()) != verified["builds"]["release"]["sha256"]
    ):
        raise ValueError("unscored renderer")
    if (
        sha(RED.read_bytes())
        != json.loads((ROOT / "reports/phase-0.json").read_bytes())["binaries"]["release/red"]
    ):
        raise ValueError("original editor changed")
    result = {}
    cases = list(journeys())
    expected = replay(oracle("release"), cases)
    for case, (name, frames) in zip(cases, expected, strict=True):
        result[name] = {
            "red": check_terminal(True, case, frames),
            "k1": check_terminal(False, case, frames),
        }
        print(name, result[name], flush=True)
    result["practice"] = check_preview()
    (WORK / "terminal.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
