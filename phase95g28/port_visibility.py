"""Compile independent scanner checks and run in empty temporary homes."""

from pathlib import Path
import os
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / ".work/phase95g28"

if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        p = Path(folder).resolve()
        for name, flags in (
            ("debug", ["-O0"]),
            ("optimized", ["-O2"]),
            ("checked", ["-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all"]),
        ):
            root = p / name
            root.mkdir()
            env = dict(os.environ, HOME=str(root), XDG_CONFIG_HOME=str(root))
            env.pop("NO_COLOR", None)
            binary = p / (name + "-test")
            subprocess.run(
                [
                    "cc",
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    *flags,
                    str(HERE / "scan_visibility.c"),
                    "-o",
                    binary,
                ],
                env=env,
                cwd=p,
                check=True,
                timeout=75,
            )
            subprocess.run([binary], cwd=root, env=env, check=True, timeout=12)
            print(name, "passed", flush=True)
