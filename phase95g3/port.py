"""Check the physical file boundary under address and undefined-behavior sanitizers."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_r import HERE, ROOT, WORK, environment

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for n in (
            "good",
            "hard",
            "skip",
            "id_rsa",
            ".env",
            "keys.pem",
            "hidden",
            "x.secret",
            "unreadable",
            "preferences",
            "protected",
        ):
            (root / n).write_text("text")
        (root / "protected").chmod(0o600)
        (root / "unreadable").chmod(0)
        (root / "empty").touch()
        (root / "sub").mkdir()
        (root / "sub/other").write_text("text")
        (root / "binary").write_bytes(b"abc\0d")
        (root / "alias").symlink_to("good")
        (root / "settings-link").symlink_to("preferences")
        os.link(root / "hard", root / "clone")
        os.mkfifo(root / "pipe")
        (root / ".ignore").write_text("skip\n")
        (root / ".git/info").mkdir(parents=True)
        (root / ".git/info/exclude").write_text("hidden\n")
        test = root / "test"
        subprocess.run(
            [
                "clang",
                "-mmacosx-version-min=15.0",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O1",
                "-fsanitize=address,undefined",
                "-fno-sanitize-recover=all",
                ROOT / "src/platform/walk.c",
                ROOT / "src/platform/host.c",
                HERE / "port_test.c",
                "-o",
                test,
            ],
            cwd=root,
            check=True,
        )
        subprocess.run(
            [test, root, root / "sub"], cwd=root, env=environment(root), timeout=15, check=True
        )
