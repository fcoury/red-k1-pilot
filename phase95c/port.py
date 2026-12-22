"""Exercise the native directory and state paths with independent sanitizers."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_c import HERE, WORK, ROOT, environment


def check():
    WORK.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for name in [
            "plugins/zzz",
            "plugins/.hidden",
            "plugins/aaa",
            "elsewhere",
            *(f"overflow/p{i}" for i in range(17)),
        ]:
            p = root / name
            (p / "src").mkdir(parents=True)
            (p / "red-plugin.toml").write_text("# fixture")
            (p / "src/main.lua").write_text("pinned" if name == "plugins/aaa" else "wrong")
        (root / "alias").symlink_to("plugins")
        (root / "plugins/redirect").symlink_to("../elsewhere")
        (root / "plugins/aaa/jump").symlink_to("../../elsewhere/src")
        (root / "plugins/aaa/src/alias.lua").symlink_to("main.lua")
        os.mkfifo(root / "plugins/aaa/fifo")
        binary = root / "port"
        subprocess.run(
            [
                "cc",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fsanitize=address,undefined",
                "-O1",
                ROOT / "src/platform/host.c",
                ROOT / "src/platform/packages.c",
                HERE / "port_test.c",
                "-o",
                binary,
            ],
            check=True,
        )
        p = subprocess.run(
            [binary], env=environment(root), capture_output=True, text=True, timeout=8, cwd=root
        )
        if p.returncode or p.stderr or list(root.glob(".red-k1-*")):
            raise RuntimeError(p.stderr[:500])
        return p.stdout


if __name__ == "__main__":
    print(check(), end="")
