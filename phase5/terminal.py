"""Supplementary check using Red's original terminal binary and disposable files."""

import fcntl
import json
import os
from pathlib import Path
import pty
import struct
import subprocess
import sys
import tempfile
import termios
import threading
import time
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK, REF, verify

sys.path.insert(0, str(REF / "scripts"))
from perf_trace import EVENT, STARTUP
from cases import public
from harness import sha

PICKS = {
    "vim-journey",
    "vim-double-count",
    "vim-dot-motion",
    "vim-macro-count",
    "helix-selection",
    "helix-word",
    "helix-insert",
}


def run(case, binary):
    name, helix, text, keys = case
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "red").mkdir()
        log = root / "red.log"
        filename = root / "fixture.txt"
        filename.write_bytes(text.encode())
        plugins = sorted(tomllib.loads((REF / "default_config.toml").read_text())["plugins"])
        mode = "helix" if helix else "vim"
        (root / "red/config.toml").write_text(f"""log_file = "{log}"
editing_model = "{mode}"
disabled_plugins = {json.dumps(plugins)}
splash = false
show_whats_new = false
fetch_release_notes = false
disable_ai = true
[updates]
mode = "off"
[lsp]
enabled = false
[clipboard]
enabled = false
[formatting]
on_save = false
[completion]
auto_trigger = false
""")
        env = dict(
            HOME=d,
            XDG_CONFIG_HOME=d,
            XDG_CACHE_HOME=d,
            TMPDIR=d,
            TERM="xterm-256color",
            LANG="en_US.UTF-8",
            PATH="/usr/bin:/bin",
            USER="pilot",
            RED_PERF="trace",
        )
        master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        proc = subprocess.Popen(
            [binary, "--root", d, filename], stdin=slave, stdout=slave, stderr=slave, cwd=d, env=env
        )
        os.close(slave)

        def drain():
            try:
                while os.read(master, 16384):
                    pass
            except OSError:
                pass

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()

        def wait_for(pattern, offset):
            end = time.monotonic() + 12
            while time.monotonic() < end and proc.poll() is None:
                contents = log.read_text(errors="replace") if log.exists() else ""
                if pattern.search(contents[offset:]):
                    return len(contents)
                time.sleep(0.005)
            raise RuntimeError(f"{name} failed waiting for {pattern.pattern}")

        try:
            at = wait_for(STARTUP, 0)
            for k in keys:
                os.write(master, k.encode())
                at = wait_for(EVENT, at)
            os.write(master, b":wq\r")
            if proc.wait(timeout=15) != 0:
                raise RuntimeError(f"{name} failed to save")
            return filename.read_bytes()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            os.close(master)
            thread.join(timeout=1)


def main():
    verify()
    from check import executable, snapshot
    from freeze import fixed
    from harness import replay

    fixed()
    verified = json.loads((WORK / "verified.json").read_bytes())
    if (
        snapshot() != verified["sources"]
        or sha(executable("release").read_bytes()) != verified["builds"]["release"]["sha256"]
    ):
        raise RuntimeError("keyboard source or executable drift")
    editor = ROOT / ".work/bin/release/red"
    if (
        sha(editor.read_bytes())
        != json.loads((ROOT / "reports/phase-0.json").read_bytes())["binaries"]["release/red"]
    ):
        raise RuntimeError("original terminal binary changed")
    cases = [case for case in public() if case[0] in PICKS]
    if {case[0] for case in cases} != PICKS:
        raise ValueError("missing terminal journey")
    expected = replay(executable("release"), cases)
    results = {}
    for case, (name, rows) in zip(cases, expected, strict=True):
        saved = run(case, editor)
        if saved != rows[-1][0]["text"].encode():
            raise ValueError(f"terminal save mismatch {name}")
        results[name] = {"keys": len(case[-1]), "saved_sha256": sha(saved)}
        print(name, "saved bytes agree", flush=True)
    (WORK / "terminal.json").write_text(json.dumps(results, indent=2) + "\n")
    verify()


if __name__ == "__main__":
    main()
