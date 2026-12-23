"""Recheck path identity, grants and malformed UTF-8 offsets on disposable projects."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g19"))
from verify_open import WORK, fixed, host, verify, environment
from reference_open import GRANT, opened, choose, keys, wait, visible, history
from cases_open import journey, WORD


def flags(exe, worker):
    grant = ["--grant-project-open", GRANT]
    search = ["--grant-project-search", GRANT]
    prefix = [exe, "--plugin-host", worker, "--plugin", "project_search.lua"]
    args = [
        grant,
        search + grant + grant,
        search + grant[:-1] + ["other/ProjectSearch"],
        search + grant[:-1] + ["project_search/Other"],
        search + grant[:-1],
    ]
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        for suffix in args:
            p = subprocess.run(
                [*prefix, *suffix],
                cwd=temp,
                env=environment(Path(temp)),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=5,
            )
            assert p.returncode != 0 and b"project" in p.stderr.lower(), p.stderr


def redirected(exe, worker):
    def setup(root, script, args):
        args.extend(["--root", "tree/project"])

    c = journey("root", path="tree/project/lib/blue.txt")
    with opened(exe, c, worker, modify=setup) as (root, run):
        choose(run, c)
        old = root / "tree"
        backup = root / ".saved"
        old.rename(backup)
        try:
            old.symlink_to(backup, target_is_directory=True)
            keys(run, ["Enter"])
            wait(
                run,
                lambda s: not visible(s) and "Cannot open result" in s[-1] and "ink.txt" in s[-2],
            )
            assert not history(root, worker)
        finally:
            if old.is_symlink():
                old.unlink()
            backup.rename(old)
        choose(run, c)
        keys(run, ["Enter"])
        wait(run, lambda s: not visible(s) and "blue.txt" in s[-2] and s[-2].endswith(" 2:4"))
        stored = json.loads((root / ".state").read_bytes())["owners"]["project_search"][
            "history_by_cwd"
        ]
        assert stored == {str(old / "project"): [WORD]}, stored


def boundary(exe, worker):
    c = journey("byte", body="hello ßorchid39\n", query=r"(?-u:\x9f)orchid39")
    with opened(exe, c, worker) as (root, run):
        assert choose(run, c)["selected"][0][1] == "lib/:1:8"
        keys(run, ["Enter"])
        wait(run, lambda s: not visible(s) and "Cannot open result" in s[-1] and "ink.txt" in s[-2])
        assert not history(root, worker)
        full = journey("valid", query=r"(?-u:\xc3\x9f)orchid39")
        choose(run, full)
        keys(run, ["Enter"])
        wait(run, lambda s: not visible(s) and "blue.txt" in s[-2] and s[-2].endswith(" 1:7"))
        assert history(root, worker) == list(full["queries"])


if __name__ == "__main__":
    fixed()
    info = json.loads((WORK / "verified.json").read_bytes())
    verify(info)
    for mode in host.MODES:
        for check in (flags, redirected, boundary):
            check(host.program(mode), host.worker(mode))
        print(
            mode,
            "denied five invalid grant combinations, root redirect and partial scalar; retries passed",
            flush=True,
        )
    verify(info)
