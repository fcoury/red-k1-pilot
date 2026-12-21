"""Compile the real pinned Red key dispatcher in a disposable host, leaving the Rust worktree clean."""

from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REF = ROOT / "reference"
WORK = ROOT / ".work/phase5"
HOST = WORK / "host"
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"
PROFILES = ("debug", "release")


def git(*args):
    return subprocess.check_output(["git", "-C", REF, *args], text=True).strip()


def verify():
    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain"):
        raise RuntimeError("Rust reference moved or dirty")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "specification/protected.sha256"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        check=True,
    )


def put(path, data):
    if not path.exists() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def stage():
    verify()
    for rel in git("ls-files", "-z").split("\0"):
        if not rel:
            continue
        data = (REF / rel).read_bytes()
        if rel == "src/editor/felix.rs":
            data += b"\n" + (HERE / "observe.rs").read_bytes()
        put(HOST / rel, data)


def compile_host(library=False):
    stage()
    env = dict(os.environ, CARGO_TARGET_DIR=str(WORK / "target"), RUSTC_WRAPPER="")
    env.pop("NO_COLOR", None)
    for mode in PROFILES:
        if not library:
            put(HOST / "src/bin/key-trace.rs", (HERE / "oracle.rs").read_bytes())
        command = [
            "cargo",
            "build",
            "--locked",
            "--manifest-path",
            str(HOST / "Cargo.toml"),
            "-p",
            "red",
        ]
        command += ["--lib"] if library else ["--bin", "key-trace"]
        if mode == "release":
            command.append("--release")
        subprocess.run(command, cwd=ROOT, env=env, check=True)
    verify()


if __name__ == "__main__":
    compile_host("--lib" in sys.argv)
