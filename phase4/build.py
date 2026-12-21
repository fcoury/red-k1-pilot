"""Reuse the pinned Phase 3 Rust library without mutating its Cargo target."""

from pathlib import Path
import hashlib
import json
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REF = ROOT / "reference"
WORK = ROOT / ".work/phase4"
PROFILES = ("debug", "release")
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"


def sha(value):
    return hashlib.sha256(value).hexdigest()


def verify():
    def git(*args):
        return subprocess.check_output(["git", "-C", REF, *args]).decode().strip()

    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain"):
        raise RuntimeError("reference must be clean at " + PIN)
    hashes = json.loads((ROOT / "reports/phase-3/verified.json").read_bytes())["sources"]
    if any(sha((ROOT / p).read_bytes()) != val for p, val in hashes.items()):
        raise RuntimeError("Phase 3 inputs changed")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "specification/protected.sha256"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        check=True,
    )


def oracle(profile):
    return WORK / profile / "rust-history"


def build():
    verify()
    WORK.mkdir(exist_ok=True, parents=True)
    source = (REF / "src/undo.rs").read_text()
    start = source.index("/// One concrete replacement applied")
    end = source.index("/// Cursor and viewport", start)
    (WORK / "anchors.rs").write_text(source[start:end])
    (WORK / "oracle.rs").write_bytes((HERE / "oracle.rs").read_bytes())
    for mode in PROFILES:
        target = ROOT / ".work/phase3/target" / mode
        deps = target / "deps"
        if not (target / "libred.rlib").exists():
            raise RuntimeError(
                "Build the Phase 3 Rust library first with python3 -B phase3/build.py --lib"
            )
        dest = oracle(mode)
        dest.parent.mkdir(exist_ok=True, parents=True)
        cmd = [
            "rustc",
            "--edition=2021",
            "-L",
            f"dependency={deps}",
            "--extern",
            f"red={target}/libred.rlib",
            WORK / "oracle.rs",
            "-o",
            dest,
        ]
        if mode == "release":
            cmd += ["-C", "opt-level=3"]
        # Cargo can build two serde feature sets. Select the one that shares
        # the Serialize/Deserialize traits used by the linked Red library.
        errors = []
        for lib in sorted(deps.glob("libserde_json-*.rlib")):
            result = subprocess.run(
                [*cmd, "--extern", f"serde_json={lib}"], capture_output=True, text=True
            )
            if result.returncode == 0:
                print(mode, dest, lib.name)
                break
            errors.append(result.stderr)
        else:
            raise RuntimeError("\n".join(errors)[:4000])
    verify()


if __name__ == "__main__":
    build()
