"""Sanitize the real native service adapters without starting any user tools."""

from pathlib import Path
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_e import ROOT, WORK, HERE, environment
from verify_e import tool

PROVIDER = r"""import os,sys,time
assert not os.getenv("UNRELATED_TOKEN")
assert os.read(0,1)==b""
if sys.argv[1]=="lines":
    assert sys.argv[2:]==["","$NAME","with spaces","a;b"]
    os.write(1,"first\r\n\n雪\ntail".encode())
    os.write(2,b"warning\n")
    sys.exit(7)
if sys.argv[1]=="limit":
    sys.stdout.buffer.write(b"x"*2097153)
elif sys.argv[1]=="overflow":
    sys.stdout.buffer.write(b"x"*262145+b"\nok\n")
else:
    os.write(1,b"ready\n")
    time.sleep(10)
"""


def check():
    WORK.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        tmp = Path(d)
        root = tmp / "workspace"
        for name in ["src/dir", ".hidden", "ignored"]:
            (root / name).mkdir(parents=True)
        (root / ".ignore").write_text("ignored/\n")
        (root / ".hidden/item").write_text("outside")
        (root / "src/dir/item").write_text("safe")
        (root / "ignored/item").write_text("ignore")
        (root / "alias").symlink_to(root / ".hidden")
        os.link(root / ".hidden/item", root / "hard")
        os.mkfifo(root / "pipe")
        exe = tmp / "native-test"
        provider = tool(tmp, PROVIDER)
        subprocess.run(
            [
                "cc",
                "-mmacosx-version-min=15.0",
                "-O1",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fsanitize=address,undefined",
                ROOT / "src/platform/jobs.c",
                ROOT / "src/platform/services.c",
                ROOT / "src/platform/walk.c",
                HERE / "port_test.c",
                "-o",
                exe,
            ],
            check=True,
        )
        p = subprocess.run(
            [exe, root, provider],
            env=dict(environment(tmp), UNRELATED_TOKEN="sentinel"),
            cwd=root,
            capture_output=True,
            text=True,
            timeout=17,
        )
        if p.returncode or p.stderr:
            raise RuntimeError(f"{p.returncode}: {p.stdout} / {p.stderr[:500]}")
        print(p.stdout, end="")


if __name__ == "__main__":
    check()
