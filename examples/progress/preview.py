"""Run Red's original fidget plugin with a local, scripted language server."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[2]


def prepare(root):
    if any(root.iterdir()):
        raise ValueError("expected an empty preview directory")
    shutil.copyfile(ROOT / "reference/plugins/fidget.lua", root / "fidget.lua")
    server = root / "fixture"
    server.write_text(f"#!{sys.executable} -ISBu\n" + (ROOT / "phase95g6/server.py").read_text())
    server.chmod(0o700)
    (root / "sample.rs").write_text("""// Red K1   /   Language server progress
//
// Watch the bottom right while you move with j and k.
// This local demo repeats two simulated jobs. Resize to move the overlay.
// The bundled fidget plugin keeps each checkmark for three seconds.
//
// Type :q to finish.

fn main() {
    let tasks = ["index", "check"];
    for task in tasks {
        println!("{}", task);
    }
}
""")


def command(root, editor, worker):
    return [
        str(editor),
        "--plugin-host",
        str(worker),
        "--plugin",
        "fidget.lua",
        "--grant-progress",
        "fidget",
        "--lsp",
        str(root / "fixture"),
        "sample.rs",
    ]


def feed(root, stop):
    while not (root / "answer").exists():
        if stop.wait(0.05):
            return
    sequence = 0
    while not stop.is_set():
        for token, kind, title, message, percentage, delay in [
            ("project", "begin", "workspace", "Indexing", 0, 1),
            ("project", "report", "", "Reading symbols", 32, 1),
            (2, "begin", "tests", "Checking", 10, 1),
            ("project", "report", "", "Reading symbols", 86, 1),
            ("project", "end", "", "Indexed", None, 1),
            (2, "report", "", "Checking", 75, 1),
            (2, "end", "", "Checked", None, 4),
        ]:
            value = dict(kind=kind, message=message)
            if title:
                value["title"] = title
            if percentage is not None:
                value["percentage"] = percentage
            pending = root / "pending"
            pending.write_text(json.dumps([dict(token=token, value=value)]))
            pending.replace(root / f"step-{sequence}")
            previous = root / f"sent-{sequence-1}"
            if previous.exists():
                (root / f"step-{sequence-1}").unlink(missing_ok=True)
                previous.unlink()
            sequence += 1
            if stop.wait(delay):
                return


def main():
    with tempfile.TemporaryDirectory(prefix="red-progress-") as d:
        root = Path(d).resolve()
        prepare(root)
        env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
        env.pop("NO_COLOR", None)
        stop = threading.Event()
        driver = threading.Thread(target=feed, args=(root, stop))
        driver.start()
        try:
            return subprocess.run(
                command(root, ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"), cwd=root, env=env
            ).returncode
        finally:
            stop.set()
            driver.join()


if __name__ == "__main__":
    raise SystemExit(main())
