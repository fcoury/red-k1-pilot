"""Recompute the Helix category transitions from the locked Rust dependencies."""

from pathlib import Path
import subprocess
import tempfile
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    deps = ROOT / ".work/phase5/target/release/deps"
    lock = tomllib.loads((ROOT / "reference/Cargo.lock").read_text())
    packages = {p["name"]: p["version"] for p in lock["package"]}
    if not subprocess.check_output(["rustc", "-V"], text=True).startswith("rustc 1.99.1 "):
        raise SystemExit("Use the pinned Rust compiler.")
    archives = {}
    for name in ("regex", "regex-syntax"):
        crate = name.replace("-", "_")
        version = packages[name]
        libs = [
            p
            for p in deps.glob(f"lib{crate}-*.rlib")
            if f"/{name}-{version}/" in (deps / (p.stem[3:] + ".d")).read_text()
        ]
        if len(libs) != 1:
            raise SystemExit(
                f"Build the Phase 5 host first. Expected one {name}-{version} archive."
            )
        archives[name] = libs[0]
    with tempfile.TemporaryDirectory() as temp:
        program = Path(temp) / "categories"
        subprocess.run(
            [
                "rustc",
                "--edition=2021",
                "-O",
                "-L",
                f"dependency={deps}",
                "--extern",
                f"regex={archives['regex']}",
                HERE / "categories.rs",
                "-o",
                program,
            ],
            check=True,
        )
        result = subprocess.check_output([program])
    if result != (ROOT / "src/editor/categories.k1").read_bytes():
        raise SystemExit("Unicode category transitions do not match the locked dependencies.")
    print("Helix category transitions match all Unicode scalar values")


if __name__ == "__main__":
    main()
