"""Build the observer from the exact pinned tree in a disposable directory."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REF = ROOT / "reference"
WORK = ROOT / ".work/phase95f"
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"
PROFILES = ("debug", "release")


def verify():
    for args, expected in [(["rev-parse", "HEAD"], PIN), (["status", "--porcelain"], "")]:
        if subprocess.check_output(["git", "-C", REF, *args], text=True).strip() != expected:
            raise ValueError("unexpected Red revision or changes")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "specification/protected.sha256"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        check=True,
    )


def observer(profile):
    return WORK / profile / "agent-trace"


def build():
    verify()
    WORK.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        host = Path(d)
        with (host / "source.tar").open("wb") as archive:
            subprocess.run(["git", "-C", REF, "archive", PIN], stdout=archive, check=True)
        subprocess.run(["tar", "-xf", "source.tar"], cwd=host, check=True)
        (host / "src/bin").mkdir(exist_ok=True)
        shutil.copyfile(HERE / "oracle.rs", host / "src/bin/agent-trace.rs")
        target = ROOT / ".work/phase5/target"
        env = dict(
            os.environ, CARGO_TARGET_DIR=str(target), RUSTC_WRAPPER="", CARGO_NET_OFFLINE="true"
        )
        for p in PROFILES:
            cmd = ["cargo", "build", "--locked", "-p", "red", "--bin", "agent-trace"]
            if p == "release":
                cmd.append("--release")
            subprocess.run(cmd, env=env, cwd=host, check=True)
            dest = observer(p)
            dest.parent.mkdir(exist_ok=True)
            shutil.copy2(target / p / "agent-trace", dest.with_suffix(".new"))
            dest.with_suffix(".new").replace(dest)
    verify()


if __name__ == "__main__":
    build()
