"""Run the existing Red unit tests in the staged text modules."""

from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, REF, WORK, MODES, verify


def test(mode):
    deps = ROOT / ".work/target-red" / mode / "deps"
    dest = WORK / mode
    source = (REF / "crates/husk-ast/src/source.rs").read_text().replace("pub mod uri;", "")
    (WORK / "reference/source.rs").write_text(source)
    harness = WORK / "reference/tests.rs"
    harness.write_text(
        "#![allow(dead_code)]\nmod source;\nmod tab_stops;\nmod text_layout;\nmod unicode_utils;\n"
    )
    (width,) = [
        p
        for p in deps.glob("libunicode_width-*.rlib")
        if "unicode-width-0.2.1/" in (deps / (p.stem[3:] + ".d")).read_text()
    ]
    binary = dest / "source-tests"
    cmd = [
        "rustc",
        "--edition=2021",
        "--test",
        harness,
        "-L",
        deps,
        "--extern",
        f"unicode_width={width}",
        "--extern",
        "unicode_segmentation",
        "--extern",
        "unicode_linebreak",
        "-o",
        binary,
    ]
    if mode == "release":
        cmd += ["-C", "opt-level=3"]
    subprocess.run(cmd, check=True)
    output = subprocess.check_output([binary, "--test-threads=1"], text=True, timeout=60)
    (dest / "tests.log").write_text(output)
    print(mode, output.strip().splitlines()[-1])


if __name__ == "__main__":
    verify()
    for mode in MODES:
        test(mode)
    verify()
