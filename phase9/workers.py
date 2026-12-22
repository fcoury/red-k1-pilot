"""Build both profiles of the isolated script runner, separate from the Red oracle."""

import json
from pathlib import Path
import sys
import os
import shutil
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import PROFILES, ROOT, WORK, verify
from harness import digest

NATIVE = ROOT / "native/plugins"


def inputs():
    paths = [NATIVE / "Cargo.toml", NATIVE / "Cargo.lock", ROOT / "scripts/build-plugins.sh"]
    paths.extend(sorted(p for p in (NATIVE / "src").iterdir() if p.suffix in (".rs", ".lua")))
    return {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in paths}


def build():
    verify()
    sources = inputs()
    target = WORK / "target"
    env = dict(os.environ, CARGO_TARGET_DIR=str(target), RUSTC_WRAPPER="")
    receipt = dict(sources=sources)
    for mode in PROFILES:
        for action in ("test", "build"):
            cmd = ["cargo", action, "--manifest-path", NATIVE / "Cargo.toml", "--locked"]
            if mode == "release":
                cmd.append("--release")
            subprocess.run(cmd, cwd=ROOT, check=True, env=env)
        dst = WORK / mode / "red-k1-plugins"
        dst.parent.mkdir(exist_ok=True, parents=True)
        temp = dst.with_suffix(".new")
        shutil.copy2(target / mode / dst.name, temp)
        temp.replace(dst)
        receipt[mode] = digest(dst.read_bytes())
    verify()
    if sources != inputs():
        raise RuntimeError("worker sources changed")
    (WORK / "workers.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    build()
