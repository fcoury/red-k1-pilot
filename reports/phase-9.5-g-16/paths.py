"""Exercise both implementations of red_load_resolved on disposable paths."""

from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / ".work/phase95g16"

PROBE = r"""
#include <fcntl.h>
#ifdef WALK_PARENTS
#undef O_NOFOLLOW_ANY
#endif
#include "host.c"

int main(int argc, char **argv) {
    if (argc != 3) return 10;
    unsigned char data[64] = {0};
    int n = red_load_resolved(argv[1], data, sizeof(data));
    if (!strcmp(argv[2], "normal")) {
        return n == 4 && !memcmp(data, "safe", 4) ? 0 : 11;
    }
    if (n >= 0 || data[0]) return 12;
    if (red_store(argv[1], (const unsigned char *)"bad", 3, NULL, 0, 2) >= 0) return 13;
    return 0;
}
"""


def check(folder, walk):
    binary = folder / "check"
    flags = ["-DWALK_PARENTS"] if walk else []
    subprocess.run(
        [
            "cc",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            ROOT / "src/platform",
            *flags,
            "-x",
            "c",
            "-",
            "-o",
            binary,
        ],
        input=PROBE,
        text=True,
        check=True,
    )
    tree = folder / "project"
    safe = tree / "lib/deep/current.rs"
    other = folder / "external/deep/current.rs"
    for p, data in [(safe, "safe"), (other, "external")]:
        p.parent.mkdir(parents=True)
        p.write_text(data)

    def probe(case):
        subprocess.run([binary, safe, case], cwd=folder, check=True)
        assert other.read_text() == "external"

    probe("normal")
    for relative in ["lib", "lib/deep", "lib/deep/current.rs"]:
        p = tree / relative
        target = folder / "external" / p.relative_to(tree / "lib")
        saved = folder / "saved"
        p.rename(saved)
        p.symlink_to(target, target_is_directory=target.is_dir())
        try:
            probe("redirect")
        finally:
            p.unlink()
            saved.rename(p)
        probe("normal")


if __name__ == "__main__":
    for walk in (False, True):
        with tempfile.TemporaryDirectory(dir=WORK) as name:
            check(Path(name).resolve(), walk)
            print(
                "openat walk" if walk else "native",
                "checked regular reads and three link replacements",
            )
