"""Build the frame observer against the existing pinned Red host, without changing its library."""

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase6"
spec = importlib.util.spec_from_file_location("pilot_host", ROOT / "phase5/build.py")
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
verify = host.verify
REF = host.REF
PROFILES = host.PROFILES
PIN = host.PIN


def oracle(mode):
    return WORK / mode / "frame-trace"


def compile_driver(modes):
    host.stage()
    target = host.WORK / "target"
    host.put(host.HOST / "src/bin/frame-trace.rs", (HERE / "oracle.rs").read_bytes())
    env = dict(os.environ, CARGO_TARGET_DIR=str(target), RUSTC_WRAPPER="")
    env.pop("NO_COLOR", None)
    for mode in modes:
        command = [
            "cargo",
            "build",
            "--locked",
            "--manifest-path",
            host.HOST / "Cargo.toml",
            "-p",
            "red",
            "--bin",
            "frame-trace",
        ]
        if mode == "release":
            command.append("--release")
        subprocess.run(command, cwd=ROOT, env=env, check=True)
        dest = oracle(mode)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target / mode / "frame-trace", dest.with_suffix(".new"))
        dest.with_suffix(".new").replace(dest)
    verify()


if __name__ == "__main__":
    compile_driver(PROFILES)
