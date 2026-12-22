"""Native provider and grant checks in an isolated directory."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_f import tool, HERE, ROOT, WORK
from reference_f import environment

PROBE = r"""import os,sys
assert os.getcwd()=="/"
assert not set(os.environ).intersection({"HOME","XDG_CONFIG_HOME","PRIVATE_SENTINEL","SSH_AUTH_SOCK"})
assert sys.stdin.buffer.readline()==b"Content-Length: 5\r\n"
assert sys.stdin.buffer.readline()==b"\r\n"
assert sys.stdin.buffer.read(5)==b"hello"
sys.stdout.buffer.write(b"Content-Length: 5\r\n\r\nclean")
sys.stdout.buffer.flush()
sys.stdin.buffer.read()
"""


def check():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for name in (
            "doc.md",
            "id_ed25519",
            "id_rsa",
            ".env",
            "a.KEY",
            "cert.PEM",
            "a.secret",
            "MyCredentials",
            "skip.txt",
            "hidden.md",
            "temporary.log",
            "config.pfx",
            "config.p12",
            ".config",
            "clone",
        ):
            (root / name).write_text("fixture")
        os.link(root / "clone", root / "dup")
        (root / "doc.link").symlink_to(root / "doc.md")
        (root / "sub").mkdir()
        (root / "sub/doc.md").write_text("nested")
        (root / ".git/info").mkdir(parents=True)
        (root / ".git/info/exclude").write_text("hidden.md\n")
        for name in ("RED.toml", "child.csv", "other.yaml"):
            (root / name).write_text("fixture")
        (root / ".gitignore").write_text("skip.txt\n**/*.csv\n**/other.yaml\n")
        (root / ".ignore").write_text("*.log\n")
        os.mkfifo(root / "pipe")
        peer = tool(root, PROBE)
        exe = root / "port"
        subprocess.run(
            [
                "cc",
                "-mmacosx-version-min=15.0",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-O1",
                "-fsanitize=address,undefined",
                ROOT / "src/platform/services.c",
                ROOT / "src/platform/walk.c",
                HERE / "port_test.c",
                "-o",
                exe,
            ],
            check=True,
        )
        p = subprocess.run(
            [exe, root, peer],
            cwd=root,
            env=dict(environment(root), PRIVATE_SENTINEL="test"),
            capture_output=True,
            text=True,
            timeout=20,
        )
        if p.returncode or p.stderr:
            raise RuntimeError(f"{p.returncode} {p.stderr[:350]}")
        print(p.stdout, end="")


if __name__ == "__main__":
    check()
