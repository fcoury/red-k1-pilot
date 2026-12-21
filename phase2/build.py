"""Compile the locked Red code and a separate Unicode library for the K1 consumer."""

import hashlib
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REF = ROOT / "reference"
WORK = ROOT / ".work/phase2"
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"
MODES = ("debug", "release")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify():
    head = subprocess.check_output(["git", "-C", REF, "rev-parse", "HEAD"], text=True).strip()
    if head != PIN or subprocess.check_output(["git", "-C", REF, "status", "--porcelain"]):
        raise RuntimeError("wrong or modified Rust reference")
    subprocess.run(
        ["shasum", "-a", "256", "-c", "specification/protected.sha256"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
    )


def compile_rust(mode, source, dest, bridge=False):
    deps = ROOT / ".work/target-red" / mode / "deps"
    args = ["rustc", "--edition=2021", "-L", f"dependency={deps}"]
    if mode == "release":
        args += ["-C", "opt-level=3"]
    if bridge:
        args += ["--crate-type", "staticlib", "-C", "panic=abort"]
    crates = ["unicode_width", "unicode_segmentation", "unicode_linebreak"]
    if not bridge:
        crates += ["ropey", "husk_ast"]
    for name in crates:
        libs = list(deps.glob(f"lib{name}-*.rlib"))
        if name == "unicode_width":
            libs = [
                lib
                for lib in libs
                if "unicode-width-0.2.1/" in (deps / (lib.stem[3:] + ".d")).read_text()
            ]
        if len(libs) != 1:
            raise RuntimeError(f"need one pinned {name} in {deps}, run verification/build.py")
        args += ["--extern", f"{name}={libs[0]}"]
    dest.parent.mkdir(exist_ok=True, parents=True)
    subprocess.run([*args, source, "-o", dest], check=True)


def function(source, marker):
    at = source.index(marker)
    end = source.index("\n    }", at) + 6
    return source[at:end]


def build():
    verify()
    src = WORK / "reference"
    src.mkdir(parents=True, exist_ok=True)
    for name in ["unicode_utils", "tab_stops", "text_layout"]:
        text = (REF / f"src/{name}.rs").read_text()
        if name == "unicode_utils":
            text = text.replace("pub(crate) mod edits;", "")
        (src / f"{name}.rs").write_text(text)
    source = (REF / "src/buffer.rs").read_text()
    # Copy only the methods that need Ropey. No alternate conversion algorithm.
    methods = [
        "pub fn position_to_char_idx(",
        "pub(crate) fn position_to_utf16(",
        "pub(crate) fn position_to_byte_idx(",
        "pub fn char_idx_to_position(",
        "pub(crate) fn byte_idx_to_position(",
        "pub(crate) fn line_char_len_without_ending(",
    ]
    (src / "methods.rs").write_text(
        "impl Buffer {\n" + "\n".join(function(source, m) for m in methods) + "\n}\n"
    )
    shutil.copy2(HERE / "oracle.rs", src / "oracle.rs")
    for mode in MODES:
        compile_rust(mode, src / "oracle.rs", WORK / mode / "oracle")
        compile_rust(mode, HERE / "unicode.rs", WORK / mode / "libs/libredunicode.a", True)
    verify()


if __name__ == "__main__":
    build()
