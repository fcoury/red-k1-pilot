"""Check the OS ports on self-contained fixtures with native sanitizers."""

from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import HERE, ROOT, WORK
from harness import environment, project, tool, encode


def check():
    files = {
        "keep.txt": "ok",
        "sub/other.txt": "also ok",
        "sub/x.log": "ignored",
        ".env": "hidden",
        ".gitignore": "*.log   \r\n",
        "node.tmp": "ignored",
        ".ignore": "*.tmp\n",
        ".rgignore": "trailing\\  \nkeep.txt\\ \n",
        "trailing ": "ignored",
        ".git/file": "hidden",
    }
    with project(files) as (root, work):
        (work / "alias").symlink_to(work / "keep.txt")
        (work / "link").symlink_to(root)
        (root / "options.json").write_bytes(encode(dict(sync=2, fragment=True)))
        exe = root / "ports"
        subprocess.run(
            [
                "cc",
                "-mmacosx-version-min=15.0",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O1",
                "-fsanitize=address,undefined",
                ROOT / "src/platform/walk.c",
                ROOT / "src/platform/services.c",
                HERE / "host_test.c",
                "-o",
                exe,
            ],
            check=True,
            timeout=60,
        )
        p = subprocess.run(
            [exe, tool(root, "formatter"), tool(root, "server")],
            cwd=work,
            env=environment(root),
            capture_output=True,
            text=True,
            timeout=15,
        )
        if p.returncode or p.stderr:
            raise RuntimeError(f"{p.returncode} {p.stdout} {p.stderr[-800:]}")
        return p.stdout.splitlines()


if __name__ == "__main__":
    print(check())
